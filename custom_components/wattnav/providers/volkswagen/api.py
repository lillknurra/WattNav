"""Client for the VW Group EU Data Act portal (OIDC login + data delivery)."""
from __future__ import annotations

import io
import json
import logging
import re
import uuid
import zipfile
import asyncio
from html.parser import HTMLParser
from urllib.parse import parse_qs, unquote, urlencode, urljoin, urlparse

import aiohttp

from .brands import BrandConfig
from .const import (
    AUTH_START_PATH,
    BASE_URL,
    CALLBACK_LOGIN_PATH,
    IDENTITY_HOSTS,
    DEFAULT_COUNTRY,
    DEFAULT_LANGUAGE,
    DOWNLOAD_PATH,
    LIST_PATH,
    METADATA_PATH,
    NO_CONTENT_SUFFIX,
    OIDC_AUTHORIZE_URL,
    OIDC_REDIRECT_URI,
    OIDC_SCOPE,
    LOGIN_TRANSIENT_HTTP_STATUSES,
    RELATION_PATH,
    USER_AGENT,
    VEHICLES_PATH,
)

_LOGGER = logging.getLogger(__name__)
# Do not expose session URLs or personal identifiers in transport logs.
_LOGGER.disabled = True
# Separate logger: fixed labels and numeric HTTP statuses, never URLs or bodies.
_AUTH_LOGGER = logging.getLogger(__name__ + ".auth")
_LOGIN_REDIRECT_STATUSES = frozenset({301, 302, 303})
_PRESERVE_METHOD_REDIRECT_STATUSES = frozenset({307, 308})
_CONSENT_GET_REDIRECT_STATUSES = _LOGIN_REDIRECT_STATUSES | _PRESERVE_METHOD_REDIRECT_STATUSES
_MAX_LOGIN_REDIRECTS = 10
_IDENTITY_CALLBACK_PATH = "/oidc/v1/oauth/client/callback"
# Diagnostic vocabulary only, never a permission to visit a URL. Unknown
# segments/keys are replaced by fixed labels, not copied from the provider.
_IDENTITY_ROUTE_SEGMENTS = frozenset({
    "oidc", "oauth", "oauth2", "v1", "v2", "client", "callback", "authorize",
    "signin-service", "login", "u", "ui", "identifier", "authenticate",
    "authentication", "consent", "users", "marketing", "marketing-consent",
    "terms-and-conditions", "termsofuse-page", "account", "accounts",
    "verify-email", "success", "error", "resume", "continue", "redirect",
    "session", "mfa", "challenge", "interaction", "sso", "logout",
})
_IDENTITY_QUERY_KEYS = (
    "code", "state", "relayState", "callback", "hmac", "error", "client_id",
    "redirect_uri", "scope", "scopes", "nonce", "prompt", "response_type",
)


class ApiError(Exception):
    """Generic API failure.

    Carries the HTTP ``status`` when the failure came from an HTTP response so
    callers can branch on it (e.g. retry 5xx, surface 400 as "delivery not
    ready") without grepping the message. ``None`` for non-HTTP failures
    (connection errors, bad JSON, …).
    """

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class LoginError(ApiError):
    """Failure during login, not a response from a data endpoint."""


class AuthError(LoginError):
    """The identity provider explicitly rejected the credentials."""


class LoginFlowError(LoginError):
    """The identity flow could not be completed; credentials are unverified."""


class ConsentRequiredError(LoginError):
    """Volkswagen requires an owner-operated account step."""


def _raise_login_failure(*, status: int, html: str = "") -> None:
    """Classify a failed login without exposing provider-controlled content."""
    if status in LOGIN_TRANSIENT_HTTP_STATUSES:
        raise LoginError("Volkswagen login service temporarily unavailable", status=status)
    if _credentials_rejected(html):
        raise AuthError("Volkswagen rejected the credentials", status=status)
    raise LoginFlowError("Volkswagen login flow could not be completed", status=status)


class _FormParser(HTMLParser):
    """Extract the first <form> action and all hidden/input fields."""

    def __init__(self) -> None:
        super().__init__()
        self.action: str | None = None
        self.fields: dict[str, str] = {}
        self._in_form = False
        self._done = False  # only capture the first form

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._done:
            return
        a = dict(attrs)
        if tag == "form" and self.action is None:
            self.action = a.get("action")
            self._in_form = True
        elif tag == "input" and self._in_form:
            name = a.get("name")
            if name:
                self.fields[name] = a.get("value") or ""
        elif tag == "button" and self._in_form:
            # Auth0 Universal Login submits ``action=default`` via the
            # primary submit button rather than a hidden input.
            name = a.get("name")
            if name and (a.get("type") or "submit") == "submit":
                self.fields[name] = a.get("value") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "form" and self._in_form:
            self._in_form = False
            self._done = True


def _parse_form(html: str) -> _FormParser:
    p = _FormParser()
    p.feed(html)
    return p


def _extract_template_model(html: str) -> dict:
    """Extract the VW identity ``templateModel`` JSON embedded in the page.

    The signin/authenticate pages carry their form state (hmac, relayState,
    prefilled email, postAction, error) in a JS object rather than HTML inputs:

        window._IDK = { templateModel: { ... }, csrf_token: '...' }
    """
    idx = html.find("templateModel")
    if idx == -1:
        return {}
    return _json_object_at(html, html.find("{", idx))


def _json_object_at(html: str, brace: int) -> dict:
    """Parse the JSON object whose opening brace is at ``brace``."""
    if brace == -1:
        return {}
    depth = 0
    for i in range(brace, len(html)):
        c = html[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(html[brace : i + 1])
                except ValueError:
                    return {}
    return {}


def _extract_csrf(html: str) -> str | None:
    """Pull the csrf_token out of the identity page's JS."""
    m = re.search(r"csrf_token\s*[:=]\s*['\"]([^'\"]+)['\"]", html)
    return m.group(1) if m else None


def _login_fields(html: str) -> tuple[dict[str, str], str | None]:
    """Collect the fields needed to POST a VW identity login step.

    Merges HTML hidden inputs with the JS templateModel/csrf so it works
    whether the page renders inputs server-side (email step) or via JS
    (password step). Returns (fields, form_action)."""
    form = _parse_form(html)
    fields: dict[str, str] = dict(form.fields)
    model = _extract_template_model(html)
    if model:
        for key in ("hmac", "relayState"):
            if model.get(key):
                fields[key] = model[key]
        email = (model.get("emailPasswordForm") or {}).get("email")
        if email:
            fields.setdefault("email", email)
    csrf = _extract_csrf(html)
    if csrf:
        fields.setdefault("_csrf", csrf)
    return fields, form.action


def _credentials_rejected(html: str) -> bool:
    """Only explicit credential error codes justify asking for a new password."""
    model = _extract_template_model(html)
    error = model.get("error")
    codes = [model.get("errorCode")]
    if isinstance(error, dict):
        codes.append(error.get("errorCode"))
    elif isinstance(error, str):
        codes.append(error)
    codes.extend(re.findall(r'data-error-code=["\']([^"\']+)["\']', html))
    known = {
        "wrongemailorpassword", "wrongemailcredentials",
        "invalidcredentials", "invalidpassword", "wrongpassword",
    }
    return any(
        isinstance(code, str) and re.sub(r"[-_]", "", code).lower() in known
        for code in codes
    )


def _is_auth0_login(url: str, fields: dict[str, str]) -> bool:
    """Return whether the IdP served Auth0 Universal Login (``/u/login``).

    CUPRA/SEAT and brands on the group IdP land here; others still use the
    classic signin-service pages with ``hmac`` / ``_csrf`` / ``relayState``.
    """
    if "/u/login" in urlparse(url).path:
        return True
    return (
        "username" in fields
        and "password" in fields
        and "state" in fields
        and "hmac" not in fields
    )


def _accept_language(language: str, country: str | None = None) -> str:
    """Build an Accept-Language header from ISO language/country codes."""
    if len(language) == 2:
        region = (country or language).upper()
        return f"{language}-{region},{language};q=0.9,en;q=0.8"
    return "en-US,en;q=0.9"


def _login_headers(
    country: str,
    language: str,
    referer: str | None = None,
) -> dict[str, str]:
    """Browser-like headers for the VW identity login flow."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,image/apng,*/*;q=0.8"
        ),
        "Accept-Language": _accept_language(language, country),
        "Cache-Control": "max-age=0",
    }
    if referer:
        headers["Referer"] = referer
        parsed = urlparse(referer)
        headers["Origin"] = f"{parsed.scheme}://{parsed.netloc}"
    return headers


def _is_owner_action(url: str) -> bool:
    """Recognize known identity consent/terms paths on validated hosts."""
    parsed = urlparse(url)
    if parsed.hostname not in IDENTITY_HOSTS:
        return False
    _assert_vw_url(url, identity_only=True)
    path = unquote(parsed.path).lower().rstrip("/")
    return (
        (path + "/").startswith("/signin-service/v1/consent/")
        or "/consent/marketing/" in path + "/"
        or "/login/ui/marketing-consent/" in path + "/"
        or "terms-and-conditions" in path.split("/")
        or "termsofuse-page" in path.split("/")
    )


def _require_owner_action(url: str) -> None:
    """Never submit a consent/terms form or replay a POST to one."""
    if _is_owner_action(url):
        raise ConsentRequiredError("Please review the requested VW account step in the portal")


def _is_classic_consent_landing(url: str, client_id: str) -> bool:
    """Allow only the observed classic landing GET, not consent action URLs."""
    parsed = urlparse(url)
    if parsed.hostname != "identity.vwgroup.io":
        return False
    _assert_vw_url(url, identity_only=True)
    # Exact path shape and only the observed passive OIDC query keys.
    query = parse_qs(parsed.query, keep_blank_values=True)
    return (
        re.fullmatch(
            r"/signin-service/v1/consent/users/[A-Za-z0-9_-]+/" + re.escape(client_id),
            parsed.path,
        ) is not None
        and not parsed.fragment
        and query.keys() <= {"scopes", "relayState", "callback", "hmac"}
        and all(len(values) == 1 for values in query.values())
        and query.get("callback", ["https://identity.vwgroup.io/oidc/v1/oauth/client/callback"])
        == ["https://identity.vwgroup.io/oidc/v1/oauth/client/callback"]
    )


def _is_portal_callback(url: str) -> bool:
    """Return whether URL is the portal's OIDC callback endpoint."""
    parsed = urlparse(url)
    return (
        parsed.netloc == urlparse(BASE_URL).netloc
        and parsed.scheme == "https"
        and parsed.path in (CALLBACK_LOGIN_PATH, CALLBACK_LOGIN_PATH + "/")
    )


def _login_destination(url: str) -> str:
    """Classify a URL using only fixed labels; never return URL components."""
    try:
        _assert_vw_url(url)
        parsed = urlparse(url)
        if _is_owner_action(url):
            return "owner_action"
        if (
            parsed.hostname == "identity.vwgroup.io"
            and parsed.path in (
                _IDENTITY_CALLBACK_PATH,
                _IDENTITY_CALLBACK_PATH + "/",
                _IDENTITY_CALLBACK_PATH + "/success",
                _IDENTITY_CALLBACK_PATH + "/success/",
            )
            and not parsed.fragment
            and not parsed.params
        ):
            return "identity_callback"
        if _is_portal_callback(url):
            return "callback"
        if parsed.hostname == urlparse(BASE_URL).hostname:
            return "portal_login" if parsed.path == "/login" else "portal_other"
        return "identity_other"
    except (ApiError, ValueError):
        return "blocked"


def _identity_redirect_signature(url: str) -> tuple[str, str, str]:
    """Fixed-label route shape and recognized query-key presence, no values.

    This is diagnostic only. It never authorizes or normalizes a destination.
    No arbitrary path segments, query names, fragments or hostnames escape.
    Bound parsing/output even if the server responds with a very long URL.
    """
    if len(url) > 8192:
        return "none", "oversize", "none"
    try:
        _assert_vw_url(url)
        parsed = urlparse(url)
        if parsed.hostname not in IDENTITY_HOSTS:
            return "none", "none", "none"
        host = "classic" if parsed.hostname == "identity.vwgroup.io" else "group"
        segments = parsed.path.split("/")[1:]
        if len(segments) > 12:
            route = "oversize"
        else:
            route = "/".join(
                segment if segment in _IDENTITY_ROUTE_SEGMENTS
                else "empty" if not segment else "redacted"
                for segment in segments
            ) or "root"
        try:
            keys = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=64)
        except ValueError:
            return host, route, "oversize"
        labels = [key for key in _IDENTITY_QUERY_KEYS if key in keys]
        if keys.keys() - set(_IDENTITY_QUERY_KEYS):
            labels.append("other")
        if parsed.fragment:
            labels.append("fragment")
        if parsed.params:
            labels.append("params")
        return host, route, "+".join(labels) or "none"
    except (ApiError, ValueError):
        return "none", "none", "none"


def _check_consent_landing_response(resp) -> None:
    """Only a passive GET may follow a known server-issued OAuth continuation."""
    if resp.status in _CONSENT_GET_REDIRECT_STATUSES and (location := resp.headers.get("Location")):
        try:
            target = urljoin(str(resp.url), location)
            if _login_destination(target) in ("identity_callback", "portal_login", "callback"):
                return
        except ValueError:
            pass
        raise LoginFlowError("Unexpected Volkswagen consent continuation", status=resp.status)
    if 200 <= resp.status < 300:
        # Do not parse, execute, submit or follow any links/forms in the body.
        raise ConsentRequiredError(
            "Please review the requested VW account step in the portal", status=resp.status
        )
    _raise_login_failure(status=resp.status)


def _authorize_url_from_redirect(location: str) -> str | None:
    """Return the IdP authorize URL from the portal's login start redirect.

    The servlet points at ``redirect.html?redirect=<authorize URL>``, a page
    that only forwards via JavaScript. A direct redirect to the IdP is
    accepted too. Anything not on a known https IdP host is rejected.
    """
    parsed = urlparse(location)
    target = location
    if parsed.netloc == urlparse(BASE_URL).netloc:
        target = parse_qs(parsed.query).get("redirect", [""])[0]
    t = urlparse(target)
    if t.scheme != "https" or t.netloc not in IDENTITY_HOSTS:
        return None
    return target


def _passed_portal_callback(resp) -> bool:
    """Return True if the redirect chain went through the portal login callback.

    ``/services/callbacklogin`` exchanges the OIDC code and sets the portal
    session cookies. Reaching it means authentication completed, regardless of
    what the final localized CMS landing page returns (some locales 4xx/5xx
    there even after a successful login).
    """
    history = getattr(resp, "history", ()) or ()
    for hop in list(history) + [resp]:
        url = getattr(hop, "url", None)
        if url is not None and _is_portal_callback(str(url)):
            return True
    return False


def _extract_vins(payload) -> list[dict]:
    """Best-effort extraction of vehicles from the (undocumented) vehicles body.

    Returns a list of {vin, nickname?} dicts. Walks the JSON for any 17-char
    VIN-like identifier so it is robust to wrapper shape ({vehicles:[]}, list, …).
    """
    vins: dict[str, dict] = {}

    def walk(node):
        if isinstance(node, dict):
            vin = node.get("vin") or node.get("vehicleIdentificationNumber")
            if isinstance(vin, str) and len(vin) == 17:
                vins.setdefault(vin, {"vin": vin})
                nick = node.get("vehicleNickname") or node.get("nickname") or node.get("modelName")
                if nick:
                    vins[vin]["nickname"] = nick
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(payload)
    return list(vins.values())


def _assert_vw_url(url: str, *, identity_only: bool = False) -> None:
    p = urlparse(url)
    allowed = IDENTITY_HOSTS if identity_only else IDENTITY_HOSTS | {urlparse(BASE_URL).hostname}
    if p.scheme != "https" or p.hostname not in allowed or p.username or p.password or p.port not in (None, 443):
        raise ApiError("Unexpected VW destination")

async def _read_limited(resp) -> bytes:
    data = bytearray()
    async for chunk in resp.content.iter_chunked(65536):
        data.extend(chunk)
        if len(data) > 8 * 1024 * 1024:
            raise ApiError("Compressed dataset exceeds size limit")
    return bytes(data)

class EudaApiClient:
    """Authenticated client for the EU Data Act portal."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        email: str,
        password: str,
        brand: BrandConfig,
        *,
        country: str = DEFAULT_COUNTRY,
        language: str = DEFAULT_LANGUAGE,
    ) -> None:
        self._session = session
        self._email = email
        self._password = password
        self._brand = brand
        self._country = (country or DEFAULT_COUNTRY).lower()
        self._language = (language or country or DEFAULT_LANGUAGE).lower()
        self._logged_in = False
        self._auth_stage = "start"
        self._reset_auth_response()

    def _auth_headers(self, referer: str | None = None) -> dict[str, str]:
        return _login_headers(self._country, self._language, referer)

    def _reset_auth_response(self) -> None:
        self._auth_http: int | str = "none"
        self._auth_redirect = "none"
        self._auth_target = "none"
        self._auth_identity_host = "none"
        self._auth_identity_route = "none"
        self._auth_identity_query = "none"
        self._auth_callback_cookie = "not_checked"

    def _record_auth_response(self, resp) -> None:
        """Capture finite diagnostic categories, not provider-controlled text."""
        status = resp.status
        self._auth_http = status if type(status) is int and 100 <= status <= 599 else "none"
        if status in _LOGIN_REDIRECT_STATUSES:
            self._auth_redirect = "standard"
        elif status in _PRESERVE_METHOD_REDIRECT_STATUSES:
            self._auth_redirect = "preserve_method"
        elif 300 <= status < 400:
            self._auth_redirect = "other"
        else:
            self._auth_redirect = "none"
        if self._auth_redirect != "none":
            location = resp.headers.get("Location")
            if not location:
                self._auth_target = "missing"
            else:
                try:
                    target = urljoin(str(resp.url), location)
                    self._auth_target = _login_destination(target)
                    (
                        self._auth_identity_host,
                        self._auth_identity_route,
                        self._auth_identity_query,
                    ) = _identity_redirect_signature(target)
                except ValueError:
                    self._auth_target = "blocked"

    def _begin_login_get(self, url: str, *, consent_landing: bool) -> None:
        destination = _login_destination(url)
        if consent_landing:
            self._auth_stage = "consent_landing"
        elif destination in ("identity_callback", "portal_login", "callback"):
            self._auth_stage = destination
        elif self._auth_stage in ("consent_landing", "identity_callback", "portal_login", "callback", "post_consent"):
            self._auth_stage = "post_consent"
        self._reset_auth_response()

    def _log_login_failure(self, outcome: str) -> None:
        _AUTH_LOGGER.warning(
            "Volkswagen login: stage=%s outcome=%s http=%s redirect=%s target=%s callback_cookie=%s "
            "identity_host=%s identity_route=%s identity_query=%s",
            self._auth_stage, outcome, self._auth_http, self._auth_redirect,
            self._auth_target, self._auth_callback_cookie,
            self._auth_identity_host, self._auth_identity_route, self._auth_identity_query,
        )

    # -- low level ---------------------------------------------------------

    async def _get(self, url: str, *, headers: dict | None = None, allow_redirects: bool = True, login: bool = False):
        h = {"User-Agent": USER_AGENT, **(headers or {})}
        for _ in range(_MAX_LOGIN_REDIRECTS + 1):
            _assert_vw_url(url)
            consent_landing = login and _is_classic_consent_landing(url, self._brand.client_id)
            if not consent_landing:
                _require_owner_action(url)
            if login:
                self._begin_login_get(url, consent_landing=consent_landing)
            resp = await self._session.get(url, headers=h, allow_redirects=False)
            if login:
                self._record_auth_response(resp)
            if consent_landing:
                try:
                    _check_consent_landing_response(resp)
                except (ApiError, ValueError):
                    resp.release()
                    raise
            redirect_statuses = _CONSENT_GET_REDIRECT_STATUSES if consent_landing else _LOGIN_REDIRECT_STATUSES
            if not allow_redirects or resp.status not in redirect_statuses:
                return resp
            location = resp.headers.get("Location")
            if not location:
                return resp
            url = urljoin(str(resp.url), location)
            resp.release()
        raise ApiError("VW redirect limit exceeded")

    async def _post_login_form(
        self,
        url: str,
        *,
        data: dict[str, str],
        referer: str,
    ):
        """POST a login form and stop after the portal callback response.

        The callback stores the authenticated session cookie and then redirects
        to a localized CMS page. Returning its response avoids downloading that
        unrelated page while preserving the cookie in the session's cookie jar.
        """
        _assert_vw_url(url, identity_only=True)
        _require_owner_action(url)
        self._reset_auth_response()
        resp = await self._session.post(
            url,
            data=data,
            headers=self._auth_headers(referer),
            allow_redirects=False,
        )
        self._record_auth_response(resp)
        return await self._follow_login_redirects(resp, from_get=False)

    async def _get_login_redirects(self, url: str, *, referer: str):
        """GET a login hop and stop after the portal callback response."""
        resp = await self._get(
            url,
            headers=self._auth_headers(referer),
            allow_redirects=False,
            login=True,
        )
        return await self._follow_login_redirects(resp, from_get=True)

    async def _follow_login_redirects(self, resp, *, from_get: bool):
        """Follow login redirects and stop on the portal callback response."""
        for _ in range(_MAX_LOGIN_REDIRECTS):
            if _is_portal_callback(str(resp.url)):
                return resp
            # A 307/308 preserves the method. Never replay a credential POST.
            # Permit it only for the already validated passive consent GET.
            passive_consent_get = from_get and _is_classic_consent_landing(str(resp.url), self._brand.client_id)
            if resp.status in _PRESERVE_METHOD_REDIRECT_STATUSES and not passive_consent_get:
                location = resp.headers.get("Location")
                resp.release()
                if location:
                    _require_owner_action(urljoin(str(resp.url), location))
                raise LoginFlowError("Unexpected method-preserving identity redirect", status=resp.status)
            redirect_statuses = _CONSENT_GET_REDIRECT_STATUSES if passive_consent_get else _LOGIN_REDIRECT_STATUSES
            if resp.status not in redirect_statuses:
                return resp
            location = resp.headers.get("Location")
            if not location:
                return resp
            redirect_url = urljoin(str(resp.url), location)
            redirect_referer = str(resp.url)
            resp.release()
            resp = await self._get(
                redirect_url,
                headers=self._auth_headers(redirect_referer),
                allow_redirects=False,
                login=True,
            )
            from_get = True

        resp.release()
        raise ApiError(
            f"Login redirect chain exceeded {_MAX_LOGIN_REDIRECTS} hops"
        )

    # -- authentication ----------------------------------------------------

    async def async_login(self) -> None:
        """Run the full OIDC login, populating the session cookie jar."""
        self._logged_in = False
        self._auth_stage = "portal_start"
        self._reset_auth_response()
        try:
            await self._do_login()
        except ApiError as err:
            outcome = (
                "owner_action" if isinstance(err, ConsentRequiredError)
                else "credentials_rejected" if isinstance(err, AuthError)
                else "flow_changed" if isinstance(err, LoginFlowError)
                else "login_failure"
            )
            self._log_login_failure(outcome)
            raise
        except (aiohttp.ClientError, TimeoutError):
            self._log_login_failure("network")
            raise LoginError("Network error during Volkswagen login") from None
        except (ValueError, TypeError, AttributeError):
            self._log_login_failure("unexpected_response")
            raise LoginFlowError("Unexpected Volkswagen login response") from None
        self._logged_in = True
        _AUTH_LOGGER.debug("Volkswagen login: outcome=session_established")

    async def _portal_authorize_url(self) -> str | None:
        """Ask the portal for the brand's authorize URL, like its login button.

        The portal decides per brand which IdP to use and sets the
        ``login_nonce`` cookie that its callback checks (#98). Returns None
        when the servlet does not answer with a usable redirect.
        """
        query = urlencode({"brand": self._brand.oidc_state_key, "method": "login"})
        referer = f"{BASE_URL}/{self._country}/{self._language}/login.html"
        async with await self._get(
            f"{BASE_URL}{AUTH_START_PATH}?{query}",
            headers=self._auth_headers(referer),
            allow_redirects=False,
            login=True,
        ) as resp:
            status = resp.status
            location = resp.headers.get("Location")
        if status == 429:
            _raise_login_failure(status=status)
        if status not in _LOGIN_REDIRECT_STATUSES or not location:
            _LOGGER.debug("login step1: portal login start returned HTTP %s", status)
            return None
        return _authorize_url_from_redirect(urljoin(BASE_URL, location))

    async def _do_login(self) -> None:
        # 1. Start the OIDC flow the way the portal's login button does. If the
        #    portal servlet fails, build the classic authorize URL ourselves.
        authorize_url = await self._portal_authorize_url()
        if authorize_url is None:
            _LOGGER.warning(
                "Portal login start failed; falling back to the classic identity URL"
            )
            authorize_url = self._authorize_url()
        self._auth_stage = "authorize"
        async with await self._get(
            authorize_url,
            headers=self._auth_headers(f"{BASE_URL}/"),
            login=True,
        ) as resp:
            signin_url = str(resp.url)
            signin_html = await resp.text()
            signin_status = resp.status
        _assert_vw_url(signin_url, identity_only=True)
        _require_owner_action(signin_url)
        if signin_status >= 400 or _credentials_rejected(signin_html):
            _raise_login_failure(status=signin_status, html=signin_html)

        fields, action = _login_fields(signin_html)

        # Auth0 Universal Login (CUPRA/SEAT): one page with username+password.
        # Classic VW identity: email identifier step, then password step.
        if _is_auth0_login(signin_url, fields):
            self._auth_stage = "password"
            await self._do_auth0_login(signin_url, fields, status=signin_status)
        else:
            await self._do_classic_login(
                signin_url, fields, action, status=signin_status
            )

    async def _do_auth0_login(
        self,
        signin_url: str,
        fields: dict[str, str],
        *,
        status: int,
    ) -> None:
        """Complete Auth0 Universal Login (``/u/login``) in one POST."""
        if "state" not in fields:
            _raise_login_failure(status=status)
        fields = dict(fields)
        fields["username"] = self._email
        fields["password"] = self._password
        fields.setdefault("action", "default")
        # Keep ``?state=`` on the URL; Auth0 expects it there and in the body.
        async with await self._post_login_form(
            signin_url,
            data=fields,
            referer=signin_url,
        ) as resp:
            await self._finish_login(resp)

    async def _do_classic_login(
        self,
        signin_url: str,
        fields: dict[str, str],
        action: str | None,
        *,
        status: int,
    ) -> None:
        """Complete the classic two-step VW identity login."""
        # 2. POST the email (identifier step). Fields come from HTML inputs
        #    and/or the JS templateModel (hmac, _csrf, relayState).
        if "hmac" not in fields or "_csrf" not in fields:
            _raise_login_failure(status=status)
        self._auth_stage = "identifier"
        fields = dict(fields)
        fields["email"] = self._email
        identifier_action = urljoin(signin_url, action or "")
        _assert_vw_url(identifier_action, identity_only=True)
        _require_owner_action(identifier_action)
        self._reset_auth_response()
        async with self._session.post(
            identifier_action,
            data=fields,
            headers=self._auth_headers(signin_url),
            allow_redirects=False,
        ) as resp:
            self._record_auth_response(resp)
            if resp.status in _PRESERVE_METHOD_REDIRECT_STATUSES:
                if location := resp.headers.get("Location"):
                    _require_owner_action(urljoin(str(resp.url), location))
                raise LoginFlowError("Unexpected identity POST redirect", status=resp.status)
            if resp.status in (301, 302, 303) and resp.headers.get("Location"):
                target = urljoin(str(resp.url), resp.headers["Location"])
                resp.release()
                async with await self._get(target, headers=self._auth_headers(signin_url), login=True) as redirected:
                    authenticate_url = str(redirected.url)
                    authenticate_html = await redirected.text()
                    auth_status = redirected.status
            else:
                authenticate_url = str(resp.url)
                authenticate_html = await resp.text()
                auth_status = resp.status
        _assert_vw_url(authenticate_url, identity_only=True)
        _require_owner_action(authenticate_url)
        if auth_status >= 400 or _credentials_rejected(authenticate_html):
            _raise_login_failure(status=auth_status, html=authenticate_html)

        # The identifier step returns the password form.
        fields2, action2 = _login_fields(authenticate_html)
        if "hmac" not in fields2 or "_csrf" not in fields2:
            _raise_login_failure(status=auth_status, html=authenticate_html)
        fields2["email"] = self._email
        fields2["password"] = self._password
        # The browser posts to the clean /login/authenticate URL with relayState
        # in the body; posting to authenticate_url (which carries ?relayState=)
        # duplicates it and is rejected with HTTP 400. Strip the query.
        if action2:
            authenticate_action = urljoin(authenticate_url, action2)
        else:
            authenticate_action = authenticate_url.split("?", 1)[0]

        self._auth_stage = "password"
        # 4. POST credentials; follow the redirect chain back to the portal,
        #    which sets the session cookies via /services/callbacklogin.
        async with await self._post_login_form(
            authenticate_action,
            data=fields2,
            referer=authenticate_url,
        ) as resp:
            await self._finish_login(resp)

    async def _finish_login(self, resp) -> None:
        """Judge the login without copying identity URLs or page contents."""
        landing = str(resp.url)
        _assert_vw_url(landing)
        _require_owner_action(landing)

        if _is_portal_callback(landing):
            self._auth_stage = "callback"
            if resp.status >= 400:
                _raise_login_failure(status=resp.status)
            token_cookie = resp.cookies.get("access_token")
            token = getattr(token_cookie, "value", token_cookie)
            self._auth_callback_cookie = "present" if token else "missing"
            if not token:
                raise LoginFlowError("Volkswagen callback did not establish a session", status=resp.status)
            return

        _raise_login_failure(status=resp.status, html=await resp.text())

    @staticmethod
    def _build_authorize_url(
        brand: BrandConfig,
        *,
        country: str = DEFAULT_COUNTRY,
        language: str = DEFAULT_LANGUAGE,
    ) -> str:
        """Construct the OIDC authorize URL (bypasses the broken AEM servlet)."""
        params = {
            "client_id": brand.client_id,
            "response_type": "code",
            "scope": OIDC_SCOPE,
            "state": brand.oidc_state(country, language),
            "redirect_uri": OIDC_REDIRECT_URI,
            "prompt": "login",
        }
        return f"{OIDC_AUTHORIZE_URL}?{urlencode(params)}"

    def _authorize_url(self) -> str:
        return self._build_authorize_url(
            self._brand,
            country=self._country,
            language=self._language,
        )

    # -- authenticated requests -------------------------------------------

    async def _get_json(self, url: str, *, headers: dict | None = None, _retry: bool = True):
        try:
            async with await self._get(url, headers=headers) as resp:
                if resp.status in (401, 403) and _retry:
                    _LOGGER.debug("Session expired (%s); re-authenticating", resp.status)
                    self._logged_in = False
                    await self.async_login()
                    return await self._get_json(url, headers=headers, _retry=False)
                if resp.status >= 400:
                    raise ApiError(
                        f"GET {url} -> HTTP {resp.status}", status=resp.status
                    )
                text = await resp.text()
        except aiohttp.ClientError as err:
            raise ApiError(f"Connection error for {url}: {err}") from err
        try:
            return json.loads(text)
        except ValueError as err:
            raise ApiError(f"Invalid JSON from {url}: {err}") from err

    async def async_ensure_login(self) -> None:
        if not self._logged_in:
            await self.async_login()

    async def async_list_vehicles(self) -> list[dict]:
        await self.async_ensure_login()
        payload = await self._get_json(f"{BASE_URL}{VEHICLES_PATH}?viewPosition=FRONT_LEFT")
        vehicles = _extract_vins(payload)
        # Always enrich with the friendly vehicleNickname from the relation
        # endpoint (the authoritative source, e.g. "ID.3").
        for veh in vehicles:
            try:
                rel = await self.async_get_relation(veh["vin"])
                nickname = (rel.get("relation") or {}).get("vehicleNickname")
                if nickname:
                    veh["nickname"] = nickname
            except LoginError:
                raise
            except ApiError:
                _LOGGER.debug("Could not fetch vehicle nickname")
        return vehicles

    async def async_get_relation(self, vin: str) -> dict:
        await self.async_ensure_login()
        # The relation endpoint requires a traceid header; it returns HTTP 400
        # without one.
        headers = {"traceid": f"vehicle-relation-fetch-{uuid.uuid4()}"}
        return await self._get_json(
            f"{BASE_URL}{RELATION_PATH.format(vin=vin)}", headers=headers
        )

    async def async_get_metadata(self, vin: str) -> dict:
        """Return the data-request metadata; ``Identifier`` is needed downstream."""
        await self.async_ensure_login()
        return await self._get_json(f"{BASE_URL}{METADATA_PATH.format(vin=vin)}")

    async def async_list_datasets(self, vin: str, identifier: str) -> list[dict]:
        """Return the rolling list of available zips: [{name, createdOn, size}]."""
        await self.async_ensure_login()
        url = f"{BASE_URL}{LIST_PATH.format(vin=vin, identifier=identifier)}"
        # The list endpoint requires the data-request type header (matching
        # metadata/partial); without it the backend returns HTTP 500.
        headers = {"type": "partial"}

        async def _fetch() -> tuple[int, str]:
            # Read body before the response context exits; assigning the
            # response to an outer variable and reading after release fails.
            async with await self._get(url, headers=headers) as resp:
                return resp.status, await resp.text()

        try:
            status, text = await _fetch()
            if status in (401, 403):
                self._logged_in = False
                await self.async_login()
                status, text = await _fetch()
            if status == 404:
                # No ZIPs delivered yet for this subscription.
                return []
            if status >= 400:
                raise ApiError(f"GET {url} -> HTTP {status}", status=status)
        except aiohttp.ClientError as err:
            raise ApiError(f"Connection error for {url}: {err}") from err
        try:
            data = json.loads(text)
        except ValueError as err:
            raise ApiError(f"Invalid JSON from {url}: {err}") from err
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return data.get("files", [])
        raise ApiError("Unexpected dataset listing JSON")

    async def async_download_dataset(self, vin: str, identifier: str, name: str) -> dict:
        """Download a specific zip by name and return the parsed JSON inside it."""
        raw = await self.async_download_dataset_raw(vin, identifier, name)
        return await asyncio.to_thread(self.parse_dataset_zip, raw, name)

    async def async_download_dataset_raw(
        self, vin: str, identifier: str, name: str
    ) -> bytes:
        """Download a portal ZIP and return the raw bytes (for local caching)."""
        await self.async_ensure_login()
        if name.endswith(NO_CONTENT_SUFFIX):
            raise ApiError(f"{name} contains no content")
        url = f"{BASE_URL}{DOWNLOAD_PATH.format(vin=vin, identifier=identifier)}"
        headers = {"filename": name, "type": "partial"}
        try:
            async with await self._get(url, headers=headers) as resp:
                if resp.status in (401, 403):
                    self._logged_in = False
                    await self.async_login()
                    async with await self._get(url, headers=headers) as resp2:
                        if resp2.status >= 400:
                            raise ApiError(
                                f"Download {name} -> HTTP {resp2.status}",
                                status=resp2.status,
                            )
                        return await _read_limited(resp2)
                if resp.status >= 400:
                    raise ApiError(
                        f"Download {name} -> HTTP {resp.status}", status=resp.status
                    )
                return await _read_limited(resp)
        except aiohttp.ClientError as err:
            raise ApiError(f"Connection error downloading {name}: {err}") from err

    @staticmethod
    def parse_dataset_zip(raw: bytes, name: str) -> dict:
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                members = [n for n in zf.namelist() if n.lower().endswith(".json")]
                if not members:
                    raise ApiError(f"No JSON inside {name}")
                if len(members) != 1 or zf.getinfo(members[0]).file_size > 16 * 1024 * 1024:
                    raise ApiError("Unexpected JSON count or uncompressed dataset size")
                with zf.open(members[0]) as fh:
                    body = fh.read(16 * 1024 * 1024 + 1)
                    if len(body) > 16 * 1024 * 1024:
                        raise ApiError("Dataset exceeds size limit")
                    result = json.loads(body.decode("utf-8"))
                    if not isinstance(result, dict):
                        raise ApiError("Dataset JSON is not an object")
                    return result
        except (zipfile.BadZipFile, ValueError) as err:
            raise ApiError(f"Could not read {name}: {err}") from err
