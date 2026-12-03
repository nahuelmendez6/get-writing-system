import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_homework_module_health_endpoint(async_client: AsyncClient) -> None:
    """Verify /api/v1/homework router is mounted and healthy."""
    response = await async_client.get("/api/v1/homework/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["module"] == "homework"
    assert payload["status"] == "healthy"
    assert "version" in payload
    assert "timestamp" in payload


@pytest.mark.asyncio
async def test_homework_router_preserves_existing_writing_routes(
    async_client: AsyncClient,
) -> None:
    """Verify OpenAPI exposes /api/v1/homework/health without breaking Writing."""
    response = await async_client.get("/api/v1/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/homework/health" in paths
    assert "/api/v1/health" in paths
    assert "/api/v1/rubrics" in paths
    assert "/api/v1/consumption/summary" in paths
