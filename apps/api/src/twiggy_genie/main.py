from fastapi import FastAPI

from twiggy_genie.auth import router as auth_router
from twiggy_genie.commerce import router as commerce_router

app = FastAPI(title="Twiggy Genie API", version="0.1.0")
app.include_router(auth_router)
app.include_router(commerce_router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}
