"""VW EU Data Act protocol constants, adapted from HA-VAG-EU-Data-Act (MIT)."""
BASE_URL = "https://eu-data-act.vwgroup-datahub.com"
IDENTITY_BASE = "https://identity.vwgroup.io"
# VW moves brands from the classic IdP to the group IdP one at a time (#98).
IDENTITY_HOSTS = frozenset({"identity.vwgroup.io", "group.identity.vwgroup.io"})
CALLBACK_LOGIN_PATH = "/services/callbacklogin"
# Portal servlet behind the login button; answers HTTP 500 without a Referer.
AUTH_START_PATH = "/services/redirect/authentication"

OIDC_AUTHORIZE_URL = IDENTITY_BASE + "/oidc/v1/authorize"
OIDC_SCOPE = "openid cars profile"
OIDC_REDIRECT_URI = BASE_URL + "/login"
DEFAULT_COUNTRY = "se"
DEFAULT_LANGUAGE = "sv"

# proxy_api paths (relative to BASE_URL)
VEHICLES_PATH = "/proxy_api/consent/me/vehicles"
RELATION_PATH = "/proxy_api/vum/v2/users/me/relations/{vin}"
METADATA_PATH = "/proxy_api/euda-apim/datarequest/vehicles/{vin}/metadata/partial"
LIST_PATH = "/proxy_api/euda-apim/datadelivery/vehicles/{vin}/{identifier}/list"
DOWNLOAD_PATH = "/proxy_api/euda-apim/datadelivery/vehicles/{vin}/{identifier}/download"


USER_AGENT = "WattNav/0.1.4"
TRANSIENT_HTTP_STATUSES = frozenset({429, 500, 502, 503, 504})
LOGIN_TRANSIENT_HTTP_STATUSES = TRANSIENT_HTTP_STATUSES | {404}
NO_CONTENT_SUFFIX = "_no_content_found.zip"
