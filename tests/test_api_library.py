"""Tests for library API endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_library_empty(client: AsyncClient):
    """Test listing library items when none exist."""
    response = await client.get("/api/library")
    assert response.status_code == 200
    data = response.json()
    assert data["items"] == []
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_create_library_item(client: AsyncClient):
    """Test creating a new library item."""
    item_data = {
        "name": "Test TV Show",
        "description": "A test TV show",
        "item_type": "tv_show",
        "destination_path": "/media/organized/test",
        "auto_process": True,
        "confidence_threshold": 0.7,
        "generate_screenshots": True,
        "generate_nfo": True,
    }

    response = await client.post("/api/library", json=item_data)
    assert response.status_code == 201

    data = response.json()
    assert data["name"] == "Test TV Show"
    assert data["description"] == "A test TV show"
    assert data["item_type"] == "tv_show"
    assert data["id"] is not None


@pytest.mark.asyncio
async def test_create_library_item_duplicate_name(client: AsyncClient):
    """Test that creating a library item with duplicate name fails."""
    item_data = {
        "name": "Duplicate Test",
        "item_type": "tv_show",
        "destination_path": "/media/organized/dup",
    }

    # Create first item
    response = await client.post("/api/library", json=item_data)
    assert response.status_code == 201

    # Try to create duplicate
    response = await client.post("/api/library", json=item_data)
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_get_library_item(client: AsyncClient):
    """Test getting a single library item."""
    # Create an item first
    create_response = await client.post("/api/library", json={
        "name": "Get Test",
        "item_type": "tv_show",
        "destination_path": "/media/organized/get",
    })
    item_id = create_response.json()["id"]

    # Get the item
    response = await client.get(f"/api/library/{item_id}")
    assert response.status_code == 200

    data = response.json()
    assert data["id"] == item_id
    assert data["name"] == "Get Test"
    assert data["item_type"] == "tv_show"


@pytest.mark.asyncio
async def test_get_library_item_not_found(client: AsyncClient):
    """Test getting a non-existent library item."""
    response = await client.get("/api/library/99999")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_library_item(client: AsyncClient):
    """Test updating a library item."""
    # Create an item
    create_response = await client.post("/api/library", json={
        "name": "Update Test",
        "item_type": "movie",
        "destination_path": "/media/organized/update",
    })
    item_id = create_response.json()["id"]

    # Update the item
    response = await client.put(f"/api/library/{item_id}", json={
        "name": "Updated Name",
        "description": "New description",
    })
    assert response.status_code == 200

    data = response.json()
    assert data["name"] == "Updated Name"
    assert data["description"] == "New description"


@pytest.mark.asyncio
async def test_delete_library_item(client: AsyncClient):
    """Test deleting a library item."""
    # Create an item
    create_response = await client.post("/api/library", json={
        "name": "Delete Test",
        "item_type": "movie",
        "destination_path": "/media/organized/delete",
    })
    item_id = create_response.json()["id"]

    # Delete the item
    response = await client.delete(f"/api/library/{item_id}")
    assert response.status_code == 204

    # Verify it's deleted
    get_response = await client.get(f"/api/library/{item_id}")
    assert get_response.status_code == 404
