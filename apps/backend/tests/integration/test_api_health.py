"""Integration tests for API health and facility endpoints."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "version" in data


@pytest.mark.asyncio
async def test_facilities_list_empty(client: AsyncClient):
    response = await client.get("/api/v1/facilities/")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_create_and_get_facility(client: AsyncClient):
    payload = {
        "name": "Test Hospital",
        "facility_type": "hospital",
        "operator_type": "public",
        "address_region": "Northern",
        "address_city": "Tamale",
        "capacity_beds": 100,
        "number_doctors": 5,
        "specialties": ["emergencyMedicine", "generalSurgery"],
    }
    create_resp = await client.post("/api/v1/facilities/", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["name"] == "Test Hospital"
    facility_id = created["id"]

    get_resp = await client.get(f"/api/v1/facilities/{facility_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == facility_id


@pytest.mark.asyncio
async def test_facility_not_found(client: AsyncClient):
    import uuid
    response = await client.get(f"/api/v1/facilities/{uuid.uuid4()}")
    assert response.status_code == 404
