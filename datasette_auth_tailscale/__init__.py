from email.header import decode_header, make_header
from functools import wraps

from datasette import hookimpl
from datasette.utils.asgi import Response
from pydantic import BaseModel, ConfigDict

LOGIN_HEADER = "tailscale-user-login"
NAME_HEADER = "tailscale-user-name"
PIC_HEADER = "tailscale-user-profile-pic"

PLUGIN_NAME = "datasette-auth-tailscale"


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    require_tailscale: bool = True


def _rfc2047_decode(value):
    if value is None:
        return None
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _settings(datasette):
    return Settings.model_validate(datasette.plugin_config(PLUGIN_NAME) or {})


def _build_actor(headers):
    login = headers.get(LOGIN_HEADER)
    if not login:
        return None
    actor = {"id": _rfc2047_decode(login)}
    name = headers.get(NAME_HEADER)
    if name:
        actor["display"] = _rfc2047_decode(name)
    pic = headers.get(PIC_HEADER)
    if pic:
        actor["picture"] = _rfc2047_decode(pic)
    return actor


@hookimpl
def startup(datasette):
    _settings(datasette)


@hookimpl
def actor_from_request(datasette, request):
    return _build_actor(request.headers)


@hookimpl
def asgi_wrapper(datasette):
    if not _settings(datasette).require_tailscale:
        return lambda asgi: asgi

    def wrap(app):
        @wraps(app)
        async def require_tailscale(scope, receive, send):
            if scope["type"] != "http":
                await app(scope, receive, send)
                return
            has_login = any(
                k.decode("latin-1").lower() == LOGIN_HEADER
                for k, _ in scope.get("headers") or []
            )
            if not has_login:
                response = Response.text(
                    "403 Forbidden: this Datasette requires Tailscale identity headers.",
                    status=403,
                )
                await response.asgi_send(send)
                return
            await app(scope, receive, send)

        return require_tailscale

    return wrap
