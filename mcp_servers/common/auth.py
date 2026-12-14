"""Bearer-token auth for the MCP servers, using the MCP SDK's TokenVerifier.

Each server has one static token, read from the environment (.env). A request without it, or with a
wrong one, gets HTTP 401 before any MCP method runs. No OAuth server issues these tokens; that (and
per-agent scopes) is the next step.
"""
import hmac
import os

from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings


class StaticTokenVerifier:
    """Accepts exactly one token: the one in the given environment variable."""

    def __init__(self, env_var: str, client_id: str):
        self.expected = os.environ.get(env_var)
        if not self.expected:
            raise RuntimeError(f"{env_var} is not set: refusing to start without auth")
        self.client_id = client_id

    async def verify_token(self, token: str) -> AccessToken | None:
        # compare_digest takes the same time whatever the input, so timing doesn't leak the token.
        if not hmac.compare_digest(token.encode(), self.expected.encode()):
            return None
        return AccessToken(token=token, client_id=self.client_id, scopes=[])


def auth_settings() -> AuthSettings:
    # The SDK requires an issuer URL. There is no OAuth server: the static token is the only credential.
    return AuthSettings(issuer_url="http://127.0.0.1", resource_server_url=None)
