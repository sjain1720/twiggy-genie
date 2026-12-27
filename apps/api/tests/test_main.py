import asyncio

from httpx import ASGITransport, AsyncClient

from twiggy_genie.main import app


async def _get_health() -> tuple[int, dict[str, str]]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
    return response.status_code, response.json()


def test_health_endpoint() -> None:
    status, payload = asyncio.run(_get_health())
    assert status == 200
    assert payload == {"status": "ok"}
