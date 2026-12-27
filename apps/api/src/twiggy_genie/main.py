from contextlib import asynccontextmanager

from fastapi import FastAPI

from twiggy_genie.auth import router as auth_router
from twiggy_genie.commerce import router as commerce_router
from twiggy_genie.genie import router as genie_router
from twiggy_genie.mcp_server import create_mcp_asgi_app, server as mcp_server


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie API", version="0.1.0", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(commerce_router)
app.include_router(genie_router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}


app.mount("/", create_mcp_asgi_app(), name="mcp")
