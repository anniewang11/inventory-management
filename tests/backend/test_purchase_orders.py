"""
Tests for purchase order API endpoints and backlog PO integration.
"""
import pytest

import mock_data


@pytest.fixture(autouse=True)
def restore_purchase_orders():
    """Snapshot and restore the in-memory purchase_orders list around each test.

    POST /api/purchase-orders appends in place, so without this a PO created
    in one test would leak into later tests (and into backlog responses).
    """
    snapshot = [dict(po) for po in mock_data.purchase_orders]
    yield
    mock_data.purchase_orders[:] = snapshot


def _valid_po_payload(backlog_item_id):
    """Build a valid create-PO request body for the given backlog item."""
    return {
        "backlog_item_id": backlog_item_id,
        "supplier_name": "Acme Industrial Supply",
        "quantity": 100,
        "unit_cost": 12.5,
        "expected_delivery_date": "2026-08-15",
        "notes": "Expedited shipping requested",
    }


class TestPurchaseOrderEndpoints:
    """Test suite for purchase-order-related endpoints."""

    def test_get_all_purchase_orders(self, client):
        """Test getting all purchase orders."""
        response = client.get("/api/purchase-orders")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_create_purchase_order(self, client):
        """Test creating a purchase order for a backlog item."""
        backlog = client.get("/api/backlog").json()
        target = next(item for item in backlog if not item["purchase_order_id"])

        response = client.post("/api/purchase-orders", json=_valid_po_payload(target["id"]))
        assert response.status_code == 201

        po = response.json()
        assert po["backlog_item_id"] == target["id"]
        assert po["supplier_name"] == "Acme Industrial Supply"
        assert po["quantity"] == 100
        assert abs(po["unit_cost"] - 12.5) < 0.01
        assert po["status"] == "Pending"
        assert "id" in po
        assert "created_date" in po

    def test_create_purchase_order_nonexistent_backlog_item(self, client):
        """Test creating a PO for a backlog item that doesn't exist."""
        response = client.post("/api/purchase-orders", json=_valid_po_payload("nonexistent-999"))
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_create_duplicate_purchase_order(self, client):
        """Test that a backlog item can only have one purchase order."""
        backlog = client.get("/api/backlog").json()
        target = next(item for item in backlog if not item["purchase_order_id"])

        first = client.post("/api/purchase-orders", json=_valid_po_payload(target["id"]))
        assert first.status_code == 201

        second = client.post("/api/purchase-orders", json=_valid_po_payload(target["id"]))
        assert second.status_code == 400
        assert "already has" in second.json()["detail"].lower()

    def test_create_purchase_order_invalid_quantity(self, client):
        """Test creating a PO with a non-positive quantity."""
        backlog = client.get("/api/backlog").json()
        payload = _valid_po_payload(backlog[0]["id"])
        payload["quantity"] = 0

        response = client.post("/api/purchase-orders", json=payload)
        assert response.status_code == 400
        assert "quantity" in response.json()["detail"].lower()

    def test_create_purchase_order_missing_fields(self, client):
        """Test creating a PO with missing required fields."""
        response = client.post("/api/purchase-orders", json={"backlog_item_id": "1"})
        assert response.status_code == 422

    def test_backlog_purchase_order_fields(self, client):
        """Test that backlog items expose PO linkage fields."""
        response = client.get("/api/backlog")
        assert response.status_code == 200

        data = response.json()
        assert len(data) > 0
        for item in data:
            assert "has_purchase_order" in item
            assert "purchase_order_id" in item
            assert "purchase_order" in item
            # The boolean flag and the id/object must always agree
            assert item["has_purchase_order"] == (item["purchase_order_id"] is not None)
            assert item["has_purchase_order"] == (item["purchase_order"] is not None)

    def test_backlog_reflects_created_purchase_order(self, client):
        """Test that a created PO shows up on its backlog item."""
        backlog = client.get("/api/backlog").json()
        target = next(item for item in backlog if not item["purchase_order_id"])

        po = client.post("/api/purchase-orders", json=_valid_po_payload(target["id"])).json()

        updated = client.get("/api/backlog").json()
        updated_item = next(item for item in updated if item["id"] == target["id"])
        assert updated_item["has_purchase_order"] is True
        assert updated_item["purchase_order_id"] == po["id"]
        assert updated_item["purchase_order"]["supplier_name"] == po["supplier_name"]
