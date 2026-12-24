import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from liubovi.bootstrap import Outside, Root, build_root
from liubovi.config import Settings
from liubovi.domain.errors import (
    InvalidInput,
    LiuboviError,
    NotFound,
    NotSignedIn,
    ProviderFailed,
    ProviderUnavailable,
    WrongPassword,
)
from liubovi.interface.http.routes import router

log = logging.getLogger(__name__)
WEB = Path(__file__).parents[2] / "web"

_STATUS: dict[type[LiuboviError], int] = {
    NotFound: 404,
    InvalidInput: 422,
    NotSignedIn: 401,
    WrongPassword: 403,
    ProviderUnavailable: 503,
    ProviderFailed: 502,
}


class _WebFiles(StaticFiles):
    """Always revalidated: there is no build step to put hashes in file names."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


async def _initiative_loop(root: Root, seconds: int) -> None:
    while True:
        try:
            for account in await root.accounts.all():
                container = await root.spaces.container(account.id)
                await container.chat.take_initiatives()
        except Exception:
            log.exception("The initiative round failed")
        await asyncio.sleep(seconds)


def create_app(settings: Settings | None = None, outside: Outside | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with build_root(settings, outside) as root:
            app.state.root = root
            loop = None
            if settings.initiative_check_seconds:
                loop = asyncio.create_task(
                    _initiative_loop(root, settings.initiative_check_seconds)
                )
            yield
            if loop:
                loop.cancel()
                await asyncio.gather(loop, return_exceptions=True)

    app = FastAPI(title="Liubovi", lifespan=lifespan)
    # Accounts can have no password: refuse requests under another name (DNS rebinding).
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts.split(","))

    @app.exception_handler(LiuboviError)
    async def explain(_: Request, error: LiuboviError) -> JSONResponse:
        return JSONResponse(
            {"code": error.code, "detail": str(error)}, _STATUS.get(type(error), 500)
        )

    app.include_router(router)
    app.mount("/", _WebFiles(directory=WEB, html=True))
    return app
