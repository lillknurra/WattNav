"""Offline regression tests; never contact Volkswagen or use real accounts."""
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import aiohttp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components/wattnav/providers"))

from volkswagen.api import (
    ApiError, AuthError, ConsentRequiredError, EudaApiClient, LoginError,
    LoginFlowError, _require_owner_action, _identity_redirect_signature,
)
from volkswagen.brands import get_brand
from volkswagen.client import request_identifier
from volkswagen.const import BASE_URL, CALLBACK_LOGIN_PATH

IDP = "https://identity.vwgroup.io"
CONSENT = (IDP + "/signin-service/v1/consent/users/example-user/"
           + get_brand("volkswagen").client_id + "?relayState=synthetic")
IDENTITY_CALLBACK = IDP + "/oidc/v1/oauth/client/callback?code=synthetic"
SIGNIN = IDP + "/signin-service/v1/login/identifier"
PASSWORD = IDP + "/signin-service/v1/login/authenticate"
CALLBACK = BASE_URL + CALLBACK_LOGIN_PATH
FORM = '<form><input name="hmac" value="dummy"><input name="_csrf" value="dummy"></form>'


class Response:
    """Minimal aiohttp-style awaitable/context response."""
    def __init__(self, url, status=200, html="", location=None, cookies=None):
        self.url = url
        self.status = status
        self.text = AsyncMock(return_value=html)
        self.headers = {"Location": location} if location else {}
        self.cookies = cookies or {}
        self.release = Mock()

    def __await__(self):
        async def result():
            return self
        return result().__await__()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.release()


class AuthTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = Mock(get=AsyncMock(), post=Mock())
        self.client = EudaApiClient(
            self.session, "fixture@example.invalid", "synthetic-password", get_brand("volkswagen")
        )

    def setup_classic(self, last):
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN),
            Response(SIGNIN, html=FORM),
            last,
        ]
        self.session.post.side_effect = [
            Response(PASSWORD, html=FORM),
            Response(PASSWORD, 302, location=last.url),
        ]

    async def test_classic_success_without_browser(self):
        self.setup_classic(Response(CALLBACK, 302, cookies={"access_token": "fixture"}))
        await self.client.async_login()
        self.assertTrue(self.client._logged_in)
        self.assertEqual(self.session.post.call_count, 2)
        self.assertEqual(self.session.post.call_args_list[1].kwargs["data"]["password"],
                         "synthetic-password")

    async def test_auth0_success_without_browser(self):
        signin = "https://group.identity.vwgroup.io/u/login?state=synthetic"
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=signin),
            Response(signin, html='<form><input name="state" value="fixture"></form>'),
            Response(CALLBACK, 302, cookies={"access_token": "fixture"}),
        ]
        self.session.post.return_value = Response(signin, 302, location=CALLBACK)
        await self.client.async_login()
        self.assertTrue(self.client._logged_in)
        self.assertEqual(self.session.post.call_count, 1)

    async def test_consent_on_first_redirect(self):
        self.session.get.side_effect = [Response(BASE_URL, 302, location=CONSENT), Response(CONSENT)]
        with self.assertRaises(ConsentRequiredError):
            await self.client.async_login()
        self.session.post.assert_not_called()
        self.assertEqual(self.session.get.await_count, 2)
        self.assertFalse(self.client._logged_in)

    async def test_consent_after_email(self):
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN), Response(SIGNIN, html=FORM), Response(CONSENT)
        ]
        self.session.post.return_value = Response(SIGNIN, 302, location=CONSENT)
        with self.assertRaises(ConsentRequiredError):
            await self.client.async_login()
        self.assertEqual(self.session.post.call_count, 1)
        self.assertNotIn("password", self.session.post.call_args.kwargs["data"])
        self.assertFalse(self.client._logged_in)

    async def test_consent_after_password_no_submit(self):
        page = Response(CONSENT, html=FORM)
        self.setup_classic(page)
        with self.assertRaises(ConsentRequiredError):
            await self.client.async_login()
        self.assertEqual(self.session.post.call_count, 2)
        self.assertEqual(self.session.get.await_count, 3)
        page.text.assert_not_awaited()
        page.release.assert_called_once()
        self.assertFalse(self.client._logged_in)

    async def test_existing_consent_server_redirect_completes_login(self):
        page = Response(CONSENT, 302, location=IDENTITY_CALLBACK)
        self.setup_classic(page)
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN),
            Response(SIGNIN, html=FORM),
            page,
            Response(IDENTITY_CALLBACK, 302, location=CALLBACK),
            Response(CALLBACK, 302, cookies={"access_token": "fixture"}),
        ]
        await self.client.async_login()
        self.assertTrue(self.client._logged_in)
        self.assertEqual(self.session.post.call_count, 2)
        self.assertEqual(self.session.get.await_count, 5)
        page.text.assert_not_awaited()

    async def test_consent_redirect_to_unexpected_action_not_followed(self):
        for target in (
            CONSENT + "&accept=true",
            IDP + "/signin-service/v1/consent/accept",
            BASE_URL + "/proxy_api/euda-apim/datarequest",
            "https://example.invalid/callback",
            "http://identity.vwgroup.io/oidc/v1/oauth/client/callback",
        ):
            with self.subTest(target=target):
                self.session.reset_mock()
                page = Response(CONSENT, 302, location=target)
                self.setup_classic(page)
                with self.assertRaises(ApiError):
                    await self.client.async_login()
                self.assertEqual(self.session.get.await_count, 3)
                self.assertEqual(self.session.post.call_count, 2)
                self.assertFalse(self.client._logged_in)
                page.release.assert_called_once()

    async def test_consent_landing_non_success_not_misclassified(self):
        for status in (304, 401, 403, 429, 503):
            with self.subTest(status=status):
                self.session.reset_mock()
                page = Response(CONSENT, status, location=IDENTITY_CALLBACK)
                self.setup_classic(page)
                with self.assertRaises(LoginError) as ctx:
                    await self.client.async_login()
                self.assertNotIsInstance(ctx.exception, (AuthError, ConsentRequiredError))
                self.assertEqual(ctx.exception.status, status)
                self.assertEqual(self.session.get.await_count, 3)
                self.assertEqual(self.session.post.call_count, 2)

    async def test_classic_callback_success_redirect_is_followed_as_get(self):
        for suffix in ("", "/"):
            for status in (302, 307, 308):
                with self.subTest(suffix=suffix, status=status):
                    self.session.reset_mock()
                    success = (IDP + "/oidc/v1/oauth/client/callback/success"
                               + suffix
                               + "?relayState=synthetic&hmac=synthetic"
                               "&client_id=synthetic&scopes=openid%20cars%20profile")
                    consent = Response(CONSENT, status, location=success)
                    self.setup_classic(consent)
                    self.session.get.side_effect = [
                        Response(BASE_URL, 302, location=SIGNIN),
                        Response(SIGNIN, html=FORM),
                        consent,
                        Response(success, 302, location=CALLBACK),
                        Response(CALLBACK, 302, cookies={"access_token": "fixture"}),
                    ]

                    await self.client.async_login()

                    self.assertTrue(self.client._logged_in)
                    self.assertEqual(self.session.post.call_count, 2)
                    self.assertEqual(self.session.get.await_count, 5)
                    self.assertEqual(self.session.get.call_args_list[3].args[0], success)
                    self.assertTrue(all(not call.kwargs["allow_redirects"]
                                        for call in self.session.get.call_args_list))

    async def test_callback_success_route_still_requires_portal_session_cookie(self):
        success = IDP + "/oidc/v1/oauth/client/callback/success?relayState=synthetic"
        consent = Response(CONSENT, 302, location=success)
        self.setup_classic(consent)
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN),
            Response(SIGNIN, html=FORM),
            consent,
            Response(success, 302, location=CALLBACK),
            Response(CALLBACK, 302),
        ]

        with self.assertRaises(LoginFlowError):
            await self.client.async_login()

        self.assertFalse(self.client._logged_in)
        self.assertEqual(self.client._auth_callback_cookie, "missing")
        self.assertEqual(self.session.post.call_count, 2)

    async def test_callback_success_near_misses_remain_blocked(self):
        for target in (
            IDP + "/oidc/v1/oauth/client/callback/success/approve",
            IDP + "/oidc/v1/oauth/client/callback/success//",
            IDP + "/oidc/v1/oauth/client/callback/success%2F",
            IDP + "/oidc/v1/oauth/client/callback/success;private",
            "https://group.identity.vwgroup.io/oidc/v1/oauth/client/callback/success",
        ):
            with self.subTest(target=target):
                consent = Response(CONSENT, 302, location=target)
                self.setup_classic(consent)
                with self.assertRaises(LoginFlowError):
                    await self.client.async_login()
                self.assertFalse(self.client._logged_in)

    async def test_passive_get_method_preserving_redirects(self):
        for status in (307, 308):
            with self.subTest(status=status):
                self.session.reset_mock()
                page = Response(CONSENT, status, location=IDENTITY_CALLBACK)
                self.setup_classic(page)
                self.session.get.side_effect = [
                    Response(BASE_URL, 302, location=SIGNIN),
                    Response(SIGNIN, html=FORM), page,
                    Response(IDENTITY_CALLBACK, 302, location=CALLBACK),
                    Response(CALLBACK, 302, cookies={"access_token": "fixture"}),
                ]
                await self.client.async_login()
                self.assertTrue(self.client._logged_in)
                self.assertEqual(self.session.post.call_count, 2)
                self.assertEqual(self.session.get.await_count, 5)
                self.assertEqual(self.session.get.call_args_list[3].args[0], IDENTITY_CALLBACK)
                self.assertTrue(all(not call.kwargs["allow_redirects"] for call in self.session.get.call_args_list))
                page.text.assert_not_awaited()
                page.release.assert_called_once()

    async def test_preserving_get_redirect_rejects_missing_or_unsafe_target(self):
        for status in (307, 308):
            for target, label in (
                (None, "missing"),
                (CONSENT + "&accept=true", "owner_action"),
                (IDP + "/unknown/synthetic-private", "identity_other"),
                (BASE_URL + "/proxy_api/datarequest", "portal_other"),
                (CALLBACK + "/synthetic-private", "portal_other"),
                (CALLBACK + "///", "portal_other"),
                ("https://example.invalid/synthetic-private", "blocked"),
                ("http://identity.vwgroup.io/oidc/v1/oauth/client/callback", "blocked"),
                ("https://identity.vwgroup.io:999/oidc/v1/oauth/client/callback", "blocked"),
                ("https://[malformed", "blocked"),
            ):
                with self.subTest(status=status, label=label):
                    self.session.reset_mock()
                    page = Response(CONSENT, status, location=target)
                    self.setup_classic(page)
                    with self.assertLogs("volkswagen.api.auth", level="WARNING") as logs:
                        with self.assertRaises(LoginFlowError) as ctx:
                            await self.client.async_login()
                    self.assertEqual(ctx.exception.status, status)
                    self.assertIn(f"http={status} redirect=preserve_method target={label}", logs.output[0])
                    self.assertNotIn("synthetic-private", logs.output[0])
                    self.assertNotIn("https://", logs.output[0])
                    self.assertEqual(self.session.get.await_count, 3)
                    self.assertEqual(self.session.post.call_count, 2)
                    self.assertFalse(self.client._logged_in)
                    page.text.assert_not_awaited()
                    page.release.assert_called_once()

    async def test_reported_302_from_consent_is_diagnosed_without_following(self):
        target = (IDP + "/signin-service/v2/login/unknown-private/continue"
                  "?relayState=private-state&private-key=private-value#private-fragment")
        page = Response(CONSENT, 302, location=target)
        self.setup_classic(page)
        with self.assertLogs("volkswagen.api.auth", level="WARNING") as logs:
            with self.assertRaises(LoginFlowError):
                await self.client.async_login()
        self.assertIn("stage=consent_landing outcome=flow_changed http=302 redirect=standard target=identity_other", logs.output[0])
        self.assertIn("identity_host=classic identity_route=signin-service/v2/login/redacted/continue identity_query=relayState+other+fragment", logs.output[0])
        self.assertNotIn("private", logs.output[0])
        self.assertNotIn("https://", logs.output[0])
        self.assertEqual(self.session.get.await_count, 3)
        self.assertEqual(self.session.post.call_count, 2)
        page.text.assert_not_awaited()
        self.assertFalse(self.client._logged_in)

    async def test_classic_identity_callback_trailing_slash(self):
        for status in (302, 307, 308):
            with self.subTest(status=status):
                self.session.reset_mock()
                target = IDP + "/oidc/v1/oauth/client/callback/?code=fixture"
                page = Response(CONSENT, status, location=target)
                self.setup_classic(page)
                self.session.get.side_effect = [
                    Response(BASE_URL, 302, location=SIGNIN), Response(SIGNIN, html=FORM),
                    page, Response(target, 302, location=CALLBACK),
                    Response(CALLBACK, 302, cookies={"access_token": "fixture"}),
                ]
                await self.client.async_login()
                self.assertTrue(self.client._logged_in)
                self.assertEqual(self.session.post.call_count, 2)
                self.assertEqual(self.session.get.await_count, 5)
                self.assertEqual(self.session.get.call_args_list[3].args[0], target)

    async def test_similar_callback_routes_remain_blocked(self):
        for target in (
            IDP + "/oidc/v1/oauth/client/callback//?code=fixture",
            IDP + "/oidc/v1/oauth/client/callback/approve",
            IDP + "/oidc/v1/oauth/client/callback%2F",
            IDP + "/oidc/v1/oauth/client/callback/#private",
            IDP + "/oidc/v1/oauth/client/callback/;private",
            "https://group.identity.vwgroup.io/oidc/v1/oauth/client/callback/",
        ):
            with self.subTest(target=target):
                self.session.reset_mock()
                page = Response(CONSENT, 302, location=target)
                self.setup_classic(page)
                with self.assertRaises(LoginFlowError):
                    await self.client.async_login()
                self.assertEqual(self.session.get.await_count, 3)
                self.assertEqual(self.session.post.call_count, 2)
                self.assertFalse(self.client._logged_in)

    def test_identity_signature_redacts_unrecognized_input_and_is_bounded(self):
        self.assertEqual(
            _identity_redirect_signature("https://group.identity.vwgroup.io/authorize?nonce=private&state=private"),
            ("group", "authorize", "state+nonce"),
        )
        self.assertEqual(
            _identity_redirect_signature(IDP + "/oidc/private%2Fcallback?private=private"),
            ("classic", "oidc/redacted", "other"),
        )
        self.assertEqual(_identity_redirect_signature(IDP + "/" + "private/" * 13),
                         ("classic", "oversize", "none"))
        self.assertEqual(_identity_redirect_signature(IDP + "/" + "x" * 8192),
                         ("none", "oversize", "none"))
        self.assertEqual(_identity_redirect_signature(IDP + "/authorize?" + "x=private&" * 65),
                         ("classic", "authorize", "oversize"))
        for url in ("http://identity.vwgroup.io/authorize", "https://evil.invalid/authorize",
                    "https://private@identity.vwgroup.io/authorize", "https://[malformed"):
            self.assertEqual(_identity_redirect_signature(url), ("none", "none", "none"))

    async def test_passive_get_portal_callback_trailing_slash(self):
        page = Response(CONSENT, 302, location=CALLBACK + "/?code=synthetic")
        self.setup_classic(page)
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN), Response(SIGNIN, html=FORM),
            page, Response(CALLBACK + "/?code=synthetic", 302, cookies={"access_token": "fixture"}),
        ]
        await self.client.async_login()
        self.assertTrue(self.client._logged_in)
        self.assertEqual(self.session.get.await_count, 4)
        self.assertEqual(self.session.post.call_count, 2)

    async def test_passive_get_relative_identity_callback(self):
        page = Response(CONSENT, 307, location="/oidc/v1/oauth/client/callback?code=synthetic")
        self.setup_classic(page)
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN), Response(SIGNIN, html=FORM),
            page, Response(IDENTITY_CALLBACK, 302, location=CALLBACK),
            Response(CALLBACK, 302, cookies={"access_token": "fixture"}),
        ]
        await self.client.async_login()
        self.assertTrue(self.client._logged_in)

    async def test_method_preserving_credential_post_not_replayed_to_callback(self):
        for status in (307, 308):
            with self.subTest(status=status):
                self.session.reset_mock()
                self.setup_classic(Response(CALLBACK))
                self.session.post.side_effect = [
                    Response(PASSWORD, html=FORM),
                    Response(PASSWORD, status, location=IDENTITY_CALLBACK),
                ]
                with self.assertLogs("volkswagen.api.auth", level="WARNING") as logs:
                    with self.assertRaises(LoginFlowError) as ctx:
                        await self.client.async_login()
                self.assertEqual(ctx.exception.status, status)
                self.assertIn(f"stage=password outcome=flow_changed http={status} redirect=preserve_method target=identity_callback", logs.output[0])
                self.assertEqual(self.session.post.call_count, 2)
                self.assertEqual(self.session.get.await_count, 2)
                self.assertFalse(self.client._logged_in)

    async def test_other_get_method_preserving_redirect_stays_blocked(self):
        page = Response(CONSENT, 302, location=IDENTITY_CALLBACK)
        self.setup_classic(page)
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN), Response(SIGNIN, html=FORM), page,
            Response(IDENTITY_CALLBACK, 307, location=CALLBACK),
        ]
        with self.assertLogs("volkswagen.api.auth", level="WARNING") as logs:
            with self.assertRaises(LoginFlowError):
                await self.client.async_login()
        self.assertIn("stage=identity_callback outcome=flow_changed http=307 redirect=preserve_method target=callback", logs.output[0])
        self.assertEqual(self.session.get.await_count, 4)
        self.assertEqual(self.session.post.call_count, 2)
        self.assertFalse(self.client._logged_in)

    async def test_later_oauth_failure_not_attributed_to_consent_landing(self):
        for url, stage, status in (
            (IDENTITY_CALLBACK, "identity_callback", 400),
            (BASE_URL + "/login?code=synthetic", "portal_login", 403),
            (CALLBACK, "callback", 502),
        ):
            with self.subTest(stage=stage):
                self.session.reset_mock()
                page = Response(CONSENT, 302, location=url)
                self.setup_classic(page)
                self.session.get.side_effect = [
                    Response(BASE_URL, 302, location=SIGNIN), Response(SIGNIN, html=FORM),
                    page, Response(url, status, html="synthetic-private"),
                ]
                with self.assertLogs("volkswagen.api.auth", level="WARNING") as logs:
                    with self.assertRaises(LoginError):
                        await self.client.async_login()
                self.assertIn(f"stage={stage} outcome=", logs.output[0])
                self.assertIn(f"http={status} redirect=none target=none", logs.output[0])
                self.assertNotIn("synthetic", logs.output[0])
                self.assertNotIn("https://", logs.output[0])
                self.assertFalse(self.client._logged_in)

    async def test_missing_callback_cookie_diagnostic(self):
        self.setup_classic(Response(CALLBACK, 302, location=BASE_URL + "/se/sv/vehicles.html"))
        with self.assertLogs("volkswagen.api.auth", level="WARNING") as logs:
            with self.assertRaises(LoginFlowError) as ctx:
                await self.client.async_login()
        self.assertEqual(ctx.exception.status, 302)
        self.assertIn("stage=callback outcome=flow_changed http=302", logs.output[0])
        self.assertIn("target=portal_other callback_cookie=missing", logs.output[0])
        self.assertNotIn("https://", logs.output[0])
        self.assertEqual(self.session.get.await_count, 3)

    async def test_network_failure_at_identity_callback_discards_previous_http(self):
        page = Response(CONSENT, 302, location=IDENTITY_CALLBACK)
        self.setup_classic(page)
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN), Response(SIGNIN, html=FORM),
            page, aiohttp.ClientError("synthetic-private"),
        ]
        with self.assertLogs("volkswagen.api.auth", level="WARNING") as logs:
            with self.assertRaises(LoginError):
                await self.client.async_login()
        self.assertIn("stage=identity_callback outcome=network http=none redirect=none target=none", logs.output[0])
        self.assertNotIn("synthetic-private", logs.output[0])
        self.assertIn("identity_host=none identity_route=none identity_query=none", logs.output[0])
        self.assertFalse(self.client._logged_in)

    async def test_only_exact_passive_consent_landing_allowed(self):
        for url in (
            CONSENT + "&accept=true",
            CONSENT + "&relayState=duplicate",
            CONSENT + "&callback=https://example.invalid/",
            CONSENT.replace("example-user/", "example-user/accept/"),
            CONSENT.replace(get_brand("volkswagen").client_id, "unknown-client"),
            IDP + "/signin-service/v1/consent/marketing/example",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ConsentRequiredError):
                    await self.client._get(url, login=True)
        with self.assertRaises(ConsentRequiredError):
            await self.client._get(CONSENT)  # ordinary data request
        self.session.get.assert_not_awaited()
        self.session.post.assert_not_called()

    async def test_sanitized_login_stage_diagnostics(self):
        self.setup_classic(Response(CONSENT, html="synthetic-private"))
        with self.assertLogs("volkswagen.api.auth", level="WARNING") as logs:
            with self.assertRaises(ConsentRequiredError):
                await self.client.async_login()
        self.assertEqual(len(logs.output), 1)
        self.assertIn("stage=consent_landing outcome=owner_action http=200 redirect=none target=none", logs.output[0])
        for private in ("synthetic", "example-user", "fixture@example.invalid", "https://"):
            self.assertNotIn(private, logs.output[0])

    async def test_consent_form_action_is_not_submitted(self):
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN),
            Response(SIGNIN, html=FORM.replace("<form>", f'<form action="{CONSENT}">')),
        ]
        with self.assertRaises(ConsentRequiredError):
            await self.client.async_login()
        self.session.post.assert_not_called()

    async def test_known_consent_pages_do_not_need_callback_fields(self):
        for url in (
            CONSENT, IDP + "/signin-service/v1/consent/marketing/example",
            "https://group.identity.vwgroup.io/v2/login/ui/marketing-consent",
            IDP + "/terms-and-conditions", IDP + "/signin-service/v1/client/termsOfUse-page",
        ):
            with self.subTest(url=url):
                response = Response(url, html=FORM)
                with self.assertRaises(ConsentRequiredError) as ctx:
                    await self.client._finish_login(response)
                self.assertNotIn("synthetic", str(ctx.exception))
                response.text.assert_not_awaited()
        self.session.post.assert_not_called()

    async def test_query_is_not_a_consent_path(self):
        _require_owner_action(SIGNIN + "?next=/signin-service/v1/consent/users/example")
        with self.assertRaises(LoginFlowError):
            await self.client._finish_login(Response(SIGNIN, html="unexpected"))

    async def test_explicit_credential_error(self):
        for html in (
            '<div data-error-code="wrong-email-or-password"></div>',
            'templateModel = {"error":{"errorCode":"invalidCredentials","text":"synthetic-private"}}',
        ):
            with self.subTest(html=html):
                with self.assertRaises(AuthError) as ctx:
                    await self.client._finish_login(Response(PASSWORD, 400, html))
                self.assertNotIn("synthetic-private", str(ctx.exception))

    async def test_unknown_error_and_missing_form_are_not_bad_credentials(self):
        for status in (200, 400, 401, 403):
            with self.subTest(status=status):
                with self.assertRaises(LoginFlowError) as ctx:
                    await self.client._finish_login(
                        Response(PASSWORD+"?relayState=synthetic-private", status,
                                 'templateModel = {"error":"synthetic-private"}')
                    )
                self.assertNotIn("synthetic-private", str(ctx.exception))
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN), Response(SIGNIN, html="unknown")
        ]
        with self.assertRaises(LoginFlowError):
            await self.client.async_login()
        self.session.post.assert_not_called()

    async def test_transient_failure_not_auth_rejection(self):
        for status in (404, 429, 500, 503):
            with self.subTest(status=status):
                with self.assertRaises(LoginError) as ctx:
                    await self.client._finish_login(
                        Response(PASSWORD, status, '<div data-error-code="wrong-email-or-password">')
                    )
                self.assertNotIsInstance(ctx.exception, (AuthError, LoginFlowError))
                self.assertEqual(ctx.exception.status, status)

    async def test_missing_callback_cookie(self):
        with self.assertRaises(LoginFlowError):
            await self.client._finish_login(Response(CALLBACK, 302))
        self.assertFalse(self.client._logged_in)

    async def test_external_redirect_not_followed(self):
        self.session.get.side_effect = [
            Response(BASE_URL, 302, location=SIGNIN),
            Response(SIGNIN, 302, location="https://example.invalid/consent/users/fixture"),
        ]
        with self.assertRaises(ApiError):
            await self.client.async_login()
        self.assertEqual(self.session.get.await_count, 2)
        self.session.post.assert_not_called()

    async def test_network_failure_sanitized(self):
        self.session.get.side_effect = aiohttp.ClientError("synthetic-private")
        with self.assertRaises(LoginError) as ctx:
            await self.client.async_login()
        self.assertNotIn("synthetic-private", str(ctx.exception))
        self.assertTrue(ctx.exception.__suppress_context__)

    async def test_timeout_diagnostic_is_sanitized(self):
        self.session.get.side_effect = TimeoutError("synthetic-private")
        with self.assertLogs("volkswagen.api.auth", level="WARNING") as logs:
            with self.assertRaises(LoginError) as ctx:
                await self.client.async_login()
        self.assertIn("stage=portal_start outcome=network http=none", logs.output[0])
        self.assertNotIn("synthetic-private", logs.output[0])
        self.assertNotIn("synthetic-private", str(ctx.exception))

    async def test_login_failure_is_not_missing_data_request(self):
        for err in (LoginFlowError("fixture", status=400), LoginError("fixture", status=404)):
            provider = Mock(async_get_metadata=AsyncMock(side_effect=err))
            with self.assertRaises(type(err)):
                await request_identifier(provider, "WVWZZZ1KZAW000001")

    async def test_rate_limit_on_portal_does_not_retry_password(self):
        self.session.get.return_value = Response(BASE_URL, 429)
        with self.assertRaises(LoginError) as ctx:
            await self.client.async_login()
        self.assertEqual(ctx.exception.status, 429)
        self.assertEqual(self.session.get.await_count, 1)
        self.session.post.assert_not_called()

    async def test_preserving_post_redirect_to_consent_never_replayed(self):
        self.setup_classic(Response(CONSENT))
        self.session.post.side_effect = [
            Response(PASSWORD, html=FORM),
            Response(PASSWORD, 307, location=CONSENT),
        ]
        with self.assertRaises(ConsentRequiredError):
            await self.client.async_login()
        self.assertEqual(self.session.post.call_count, 2)
        self.assertEqual(self.session.get.await_count, 2)

    async def test_callback_error_even_with_cookie_is_not_success(self):
        with self.assertRaises(LoginError):
            await self.client._finish_login(
                Response(CALLBACK, 503, cookies={"access_token": "fixture"})
            )

    async def test_encoded_consent_path_is_not_submitted(self):
        url = IDP + "/signin-service/v1/%63onsent/users/example"
        with self.assertRaises(ConsentRequiredError):
            await self.client._post_login_form(url, data={}, referer=SIGNIN)
        self.session.post.assert_not_called()

    async def test_auth_failure_does_not_log_private_details(self):
        import logging
        logger = logging.getLogger("volkswagen.api")
        original_disabled = logger.disabled
        logger.disabled = False
        try:
            with self.assertNoLogs(logger, level="DEBUG"):
                with self.assertRaises(LoginFlowError):
                    await self.client._finish_login(
                        Response(PASSWORD+"?relayState=synthetic-private", 400,
                                 'templateModel = {"error":"synthetic-private"}')
                    )
        finally:
            logger.disabled = original_disabled
