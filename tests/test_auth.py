"""
Tests for the Fitbit OAuth auth endpoints.
Fitbit API calls are fully mocked — no network required.
"""
import pytest
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
async def test_fitbit_login_redirects(client):
    resp = await client.get("/auth/fitbit/login", follow_redirects=False)
    assert resp.status_code in (302, 307)
    assert "fitbit.com/oauth2/authorize" in resp.headers["location"]


@pytest.mark.asyncio
async def test_fitbit_login_mobile_redirects(client):
    resp = await client.get("/auth/fitbit/login?source=mobile", follow_redirects=False)
    assert resp.status_code in (302, 307)
    location = resp.headers["location"]
    assert "fitbit.com/oauth2/authorize" in location


@pytest.mark.asyncio
async def test_fitbit_callback_invalid_state(client):
    resp = await client.get("/auth/fitbit/callback?code=abc&state=invalid_state")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_fitbit_callback_valid_state_creates_user(client, db_session):
    from app.api.auth import _pending_states

    # Simulate a state that was registered
    state = "test_valid_state_xyz"
    _pending_states.add(state)

    fake_tokens = {
        "access_token": "acc_123",
        "refresh_token": "ref_456",
        "expires_in": 28800,
        "user_id": "fitbit_abc",
    }
    fake_profile = {"user": {"displayName": "Kyle"}}

    with patch("app.api.auth.fitbit_svc.exchange_code_for_tokens", new_callable=AsyncMock) as mock_exchange, \
         patch("app.api.auth.fitbit_svc.get_fitbit_profile", new_callable=AsyncMock) as mock_profile:
        mock_exchange.return_value = fake_tokens
        mock_profile.return_value = fake_profile

        resp = await client.get(f"/auth/fitbit/callback?code=test_code&state={state}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["fitbit_user_id"] == "fitbit_abc"
    assert data["display_name"] == "Kyle"
    assert "user_id" in data


@pytest.mark.asyncio
async def test_fitbit_callback_mobile_state_deep_links(client, db_session):
    from app.api.auth import _pending_states

    state = "mobile:test_mobile_state_abc"
    _pending_states.add(state)

    fake_tokens = {
        "access_token": "acc_mobile",
        "refresh_token": "ref_mobile",
        "expires_in": 28800,
        "user_id": "fitbit_mobile_user",
    }

    with patch("app.api.auth.fitbit_svc.exchange_code_for_tokens", new_callable=AsyncMock) as mock_exchange, \
         patch("app.api.auth.fitbit_svc.get_fitbit_profile", new_callable=AsyncMock) as mock_profile:
        mock_exchange.return_value = fake_tokens
        mock_profile.return_value = {"user": {"displayName": "Mobile User"}}

        resp = await client.get(
            f"/auth/fitbit/callback?code=mobile_code&state={state}",
            follow_redirects=False,
        )

    assert resp.status_code in (302, 307)
    assert resp.headers["location"].startswith("fitbitshim://auth")
    assert "user_id=" in resp.headers["location"]
