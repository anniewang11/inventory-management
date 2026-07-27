"""
Tests for restocking API endpoints (recommendations + orders).
"""
from datetime import datetime, timedelta
import re

import pytest


class TestRestockRecommendationEndpoints:
    """Test suite for the budget-based restock recommendation endpoint."""

    def test_get_recommendations_structure(self, client):
        """Test recommendation response structure at a mid-range budget."""
        response = client.get("/api/restock/recommendations?budget=2000")
        assert response.status_code == 200

        data = response.json()
        assert data["budget"] == 2000
        assert "total_cost" in data
        assert "remaining_budget" in data
        assert isinstance(data["items"], list)
        assert len(data["items"]) > 0

        first_item = data["items"][0]
        for field in [
            "item_sku", "item_name", "trend", "current_demand",
            "forecasted_demand", "shortfall", "unit_cost", "lead_time_days",
            "recommended_quantity", "line_cost", "partial",
        ]:
            assert field in first_item

        assert isinstance(first_item["recommended_quantity"], int)
        assert isinstance(first_item["line_cost"], (int, float))
        assert isinstance(first_item["partial"], bool)

    def test_get_recommendations_zero_budget(self, client):
        """Test that a zero budget returns no recommendations."""
        response = client.get("/api/restock/recommendations?budget=0")
        assert response.status_code == 200

        data = response.json()
        assert data["items"] == []
        assert data["total_cost"] == 0
        assert data["remaining_budget"] == 0

    def test_get_recommendations_budget_below_cheapest_item(self, client):
        """Test a budget below the cheapest unit cost ($6.25) returns nothing."""
        response = client.get("/api/restock/recommendations?budget=5")
        assert response.status_code == 200

        data = response.json()
        assert data["items"] == []

    def test_get_recommendations_missing_budget(self, client):
        """Test that budget is a required parameter."""
        response = client.get("/api/restock/recommendations")
        assert response.status_code == 422

    def test_get_recommendations_negative_budget(self, client):
        """Test that a negative budget is rejected."""
        response = client.get("/api/restock/recommendations?budget=-100")
        assert response.status_code == 422

    def test_recommendations_urgency_ordering(self, client):
        """Test increasing-trend items lead, ranked by shortfall descending."""
        response = client.get("/api/restock/recommendations?budget=10000")
        data = response.json()

        skus = [item["item_sku"] for item in data["items"]]
        # FLT-405 and WDG-001 tie on shortfall 150; SKU tiebreak puts FLT first
        assert skus[:3] == ["FLT-405", "WDG-001", "GSK-203"]

    def test_recommendations_large_budget_full_fill(self, client):
        """Test a budget covering everything fills all shortfalls exactly."""
        response = client.get("/api/restock/recommendations?budget=10000")
        data = response.json()

        # 8 of 9 forecasts have positive shortfall (MTR-304 is decreasing)
        assert len(data["items"]) == 8
        assert all(not item["partial"] for item in data["items"])
        assert abs(data["total_cost"] - 4093.78) < 0.01

        skus = [item["item_sku"] for item in data["items"]]
        assert "MTR-304" not in skus

    def test_recommendations_partial_fill(self, client):
        """Test greedy partial fill: budget=1000 buys FLT fully, WDG partially."""
        response = client.get("/api/restock/recommendations?budget=1000")
        data = response.json()

        assert len(data["items"]) == 2

        flt = data["items"][0]
        assert flt["item_sku"] == "FLT-405"
        assert flt["recommended_quantity"] == 150
        assert abs(flt["line_cost"] - 937.50) < 0.01
        assert flt["partial"] is False

        # $62.50 left buys 5 of WDG-001's 150-unit shortfall
        wdg = data["items"][1]
        assert wdg["item_sku"] == "WDG-001"
        assert wdg["recommended_quantity"] == 5
        assert abs(wdg["line_cost"] - 62.50) < 0.01
        assert wdg["partial"] is True

        assert abs(data["total_cost"] - 1000.0) < 0.01
        assert abs(data["remaining_budget"]) < 0.01

    def test_line_cost_calculation(self, client):
        """Test that line costs equal quantity times unit cost."""
        response = client.get("/api/restock/recommendations?budget=3000")
        data = response.json()

        for item in data["items"]:
            expected = item["recommended_quantity"] * item["unit_cost"]
            assert abs(item["line_cost"] - expected) < 0.01

    def test_demand_forecasts_include_restock_fields(self, client):
        """Test /api/demand exposes the new unit_cost and lead_time_days fields."""
        response = client.get("/api/demand")
        assert response.status_code == 200

        data = response.json()
        for forecast in data:
            assert isinstance(forecast["unit_cost"], (int, float))
            assert isinstance(forecast["lead_time_days"], int)
            assert forecast["unit_cost"] > 0
            assert forecast["lead_time_days"] > 0


class TestRestockOrderEndpoints:
    """Test suite for creating and listing restock orders."""

    def test_create_restock_order(self, client):
        """Test submitting a restock order (happy path)."""
        response = client.post("/api/restock/orders", json={
            "budget": 2000,
            "items": [
                {"item_sku": "FLT-405", "quantity": 150},
                {"item_sku": "CTL-330", "quantity": 1},
            ],
        })
        assert response.status_code == 201

        order = response.json()
        assert re.fullmatch(r"RST-2025-\d{4}", order["order_number"])
        assert order["status"] == "Submitted"
        # 150 * 6.25 + 1 * 145.00
        assert abs(order["total_cost"] - 1082.50) < 0.01
        # Order-level lead time is the slowest item: max(4, 21)
        assert order["lead_time_days"] == 21

        created = datetime.fromisoformat(order["created_date"])
        expected = datetime.fromisoformat(order["expected_delivery"])
        assert expected - created == timedelta(days=21)

        # Server re-derives item details from forecasts, not the request
        flt = next(i for i in order["items"] if i["item_sku"] == "FLT-405")
        assert flt["item_name"] == "Oil Filter Cartridge"
        assert flt["unit_cost"] == 6.25
        assert abs(flt["line_cost"] - 937.50) < 0.01

    def test_created_order_appears_in_list(self, client):
        """Test that a created order shows up in GET /api/restock/orders."""
        # In-memory list persists across tests in the module, so assert on
        # the delta rather than an absolute count.
        before = len(client.get("/api/restock/orders").json())

        create_response = client.post("/api/restock/orders", json={
            "items": [{"item_sku": "GSK-203", "quantity": 10}],
        })
        assert create_response.status_code == 201
        created_order = create_response.json()

        response = client.get("/api/restock/orders")
        assert response.status_code == 200

        data = response.json()
        assert len(data) == before + 1
        assert any(o["order_number"] == created_order["order_number"] for o in data)

    def test_create_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected with 400."""
        response = client.post("/api/restock/orders", json={
            "items": [{"item_sku": "FAKE-999", "quantity": 5}],
        })
        assert response.status_code == 400

        data = response.json()
        assert "detail" in data
        assert "FAKE-999" in data["detail"]

    def test_create_order_empty_items(self, client):
        """Test that an order with no items is rejected with 400."""
        response = client.post("/api/restock/orders", json={"items": []})
        assert response.status_code == 400

    def test_create_order_zero_quantity(self, client):
        """Test that a zero quantity fails Pydantic validation (gt=0)."""
        response = client.post("/api/restock/orders", json={
            "items": [{"item_sku": "FLT-405", "quantity": 0}],
        })
        assert response.status_code == 422
