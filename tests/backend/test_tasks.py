"""
Tests for tasks API endpoints.
"""
import pytest

import mock_data


@pytest.fixture(autouse=True)
def restore_tasks():
    """Snapshot and restore the in-memory tasks list around each test.

    The task endpoints mutate mock_data.tasks in place, so without this
    a created/deleted task would leak into later tests.
    """
    snapshot = [dict(t) for t in mock_data.tasks]
    yield
    mock_data.tasks[:] = snapshot


class TestTasksEndpoints:
    """Test suite for task-related endpoints."""

    def test_get_all_tasks(self, client):
        """Test getting all tasks."""
        response = client.get("/api/tasks")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        first_task = data[0]
        assert "id" in first_task
        assert "title" in first_task
        assert "priority" in first_task
        assert "dueDate" in first_task
        assert "status" in first_task

    def test_task_field_values(self, client):
        """Test that tasks have valid priority/status values and string ids."""
        response = client.get("/api/tasks")
        data = response.json()

        for task in data:
            assert task["priority"] in ["high", "medium", "low"]
            assert task["status"] in ["pending", "completed"]
            # String ids ("task-N") so API tasks never collide with the
            # frontend's integer-id mock tasks in useAuth.js
            assert isinstance(task["id"], str)
            assert task["id"].startswith("task-")

    def test_create_task(self, client):
        """Test creating a new task."""
        payload = {
            "title": "Write quarterly summary",
            "priority": "medium",
            "dueDate": "2026-08-10",
        }
        response = client.post("/api/tasks", json=payload)
        assert response.status_code == 201

        task = response.json()
        assert task["title"] == payload["title"]
        assert task["priority"] == payload["priority"]
        assert task["dueDate"] == payload["dueDate"]
        assert task["status"] == "pending"
        assert task["id"].startswith("task-")

        # Created task appears in the list
        all_tasks = client.get("/api/tasks").json()
        assert any(t["id"] == task["id"] for t in all_tasks)

    def test_create_task_invalid_priority(self, client):
        """Test creating a task with an invalid priority."""
        payload = {"title": "Bad task", "priority": "urgent", "dueDate": "2026-08-10"}
        response = client.post("/api/tasks", json=payload)
        assert response.status_code == 400

        data = response.json()
        assert "detail" in data
        assert "priority" in data["detail"].lower()

    def test_create_task_missing_fields(self, client):
        """Test creating a task with missing required fields."""
        response = client.post("/api/tasks", json={"title": "No priority"})
        assert response.status_code == 422

    def test_toggle_task(self, client):
        """Test toggling a task between pending and completed."""
        task = client.post(
            "/api/tasks",
            json={"title": "Toggle me", "priority": "low", "dueDate": "2026-08-10"},
        ).json()
        assert task["status"] == "pending"

        response = client.patch(f"/api/tasks/{task['id']}")
        assert response.status_code == 200
        assert response.json()["status"] == "completed"

        # Toggling again returns it to pending
        response = client.patch(f"/api/tasks/{task['id']}")
        assert response.status_code == 200
        assert response.json()["status"] == "pending"

    def test_toggle_nonexistent_task(self, client):
        """Test toggling a task that doesn't exist."""
        response = client.patch("/api/tasks/task-9999")
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_delete_task(self, client):
        """Test deleting a task."""
        task = client.post(
            "/api/tasks",
            json={"title": "Delete me", "priority": "high", "dueDate": "2026-08-10"},
        ).json()

        response = client.delete(f"/api/tasks/{task['id']}")
        assert response.status_code == 200

        all_tasks = client.get("/api/tasks").json()
        assert not any(t["id"] == task["id"] for t in all_tasks)

    def test_delete_nonexistent_task(self, client):
        """Test deleting a task that doesn't exist."""
        response = client.delete("/api/tasks/task-9999")
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_task_ids_not_reused_after_delete(self, client):
        """Test that a deleted task's id is never reassigned."""
        first = client.post(
            "/api/tasks",
            json={"title": "First", "priority": "low", "dueDate": "2026-08-10"},
        ).json()
        client.delete(f"/api/tasks/{first['id']}")

        second = client.post(
            "/api/tasks",
            json={"title": "Second", "priority": "low", "dueDate": "2026-08-10"},
        ).json()
        # Ids derive from the max existing suffix, so deletion must not
        # cause the old id to be handed out again (stale frontend refs)
        assert second["id"] != first["id"]
