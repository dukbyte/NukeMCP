"""Read-only Streamable HTTP behind a TLS reverse proxy and external OAuth issuer."""
import asyncio
import os
from urllib.parse import urlsplit

from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings


class Verifier:
    def __init__(self, issuer, resource, jwks):
        import jwt
        self.issuer = issuer
        self.resource = resource
        self.keys = jwt.PyJWKClient(jwks, timeout=5)

    def verify(self, token):
        import jwt
        try:
            key = self.keys.get_signing_key_from_jwt(token)
            claims = jwt.decode(token, key.key, algorithms=["RS256"], audience=self.resource,
                issuer=self.issuer, options={"require": ["exp", "iss", "aud", "sub", "client_id", "scope"]})
            return AccessToken(token=token, client_id=claims["client_id"], subject=claims["sub"],
                               scopes=claims["scope"].split(), expires_at=claims["exp"], resource=self.resource)
        except (jwt.PyJWTError, ValueError, TypeError, AttributeError):
            return None

    async def verify_token(self, token):
        return await asyncio.to_thread(self.verify, token)


def application(port):
    from .server import create_server
    issuer, resource, jwks = (os.environ.get("NUKEMCP_" + k, "") for k in ("ISSUER", "RESOURCE", "JWKS"))
    for value in (issuer, resource, jwks):
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.username or url.fragment or url.query:
            raise ValueError("Configure HTTPS NUKEMCP_ISSUER, NUKEMCP_RESOURCE and NUKEMCP_JWKS")
    public = urlsplit(resource)
    if public.path != "/mcp":
        raise ValueError("NUKEMCP_RESOURCE must end in /mcp")
    auth = AuthSettings(issuer_url=issuer, resource_server_url=resource,
                        required_scopes=["nuke.read"], validate_token_resource=True)
    security = TransportSecuritySettings(enable_dns_rebinding_protection=True,
        allowed_hosts=[public.netloc, f"127.0.0.1:{port}"], allowed_origins=["https://" + public.netloc])
    server = create_server(remote=True, auth=auth, transport_security=security,
        token_verifier=Verifier(issuer, resource, jwks), stateless_http=True,
        max_request_body_size=65536, json_response=True)
    return server.streamable_http_app()


def serve(port):
    import uvicorn
    uvicorn.run(application(port), host="127.0.0.1", port=port, access_log=False, log_level="warning")
