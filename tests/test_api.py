"""Basic API tests."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_route_registry_working():
    """Test that the route registry successfully registered routes."""
    # Get all registered routes
    routes = []
    for route in app.routes:
        if hasattr(route, "methods") and hasattr(route, "path"):
            routes.append(route.path)

    # Should have our API routes registered
    expected_routes = ["/api/v1/health/readiness", "/api/v1/health/liveness", "/api/v1/users/me"]

    for expected_route in expected_routes:
        assert expected_route in routes, f"Route {expected_route} not found. Available routes: {routes}"


def test_health_readiness():
    """Test the health readiness endpoint."""
    response = client.get("/api/v1/health/readiness")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert "timestamp" in data


def test_health_liveness():
    """Test the health liveness endpoint."""
    response = client.get("/api/v1/health/liveness")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "alive"
    assert "timestamp" in data


def test_root_endpoint():
    """Test that root returns 404 (no route defined)."""
    response = client.get("/")
    assert response.status_code == 404
