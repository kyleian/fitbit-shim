"""
Fitbit API client — OAuth2 token management + food-log upload.

Fitbit Web API docs:
  https://dev.fitbit.com/build/reference/web-api/nutrition/create-food-log/

POST /1/user/-/foods/log.json
  date        YYYY-MM-DD
  foodName    str
  calories    int
  mealTypeId  1=Breakfast 2=Morning Snack 3=Lunch 4=Afternoon Snack 5=Dinner 6=Anytime
  unitId      304 (serving) — safest generic unit
  amount      serving amount (float)
"""
from __future__ import annotations

import base64
from datetime import datetime, timezone, timedelta
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import get_settings
from app.models.user import User

settings = get_settings()

MEAL_TYPE_MAP: dict[str, int] = {
    "breakfast": 1,
    "morning snack": 2,
    "lunch": 3,
    "afternoon snack": 4,
    "dinner": 5,
    "anytime": 6,
}
DEFAULT_UNIT_ID = 304  # "Serving" — Fitbit's generic unit


def _basic_auth_header() -> str:
    token = base64.b64encode(
        f"{settings.fitbit_client_id}:{settings.fitbit_client_secret}".encode()
    ).decode()
    return f"Basic {token}"


async def refresh_access_token(user: User, db: AsyncSession) -> User:
    """Exchange refresh_token for a new access_token and persist it."""
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            settings.fitbit_token_url,
            headers={
                "Authorization": _basic_auth_header(),
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={
                "grant_type": "refresh_token",
                "refresh_token": user.refresh_token,
            },
        )
        resp.raise_for_status()
        data = resp.json()

    user.access_token = data["access_token"]
    user.refresh_token = data.get("refresh_token", user.refresh_token)
    user.token_expires_at = datetime.now(tz=timezone.utc) + timedelta(seconds=data["expires_in"])
    user.updated_at = datetime.utcnow()
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def _get_valid_token(user: User, db: AsyncSession) -> str:
    """Return a valid access token, refreshing if needed."""
    if user.token_expires_at and user.token_expires_at <= datetime.now(tz=timezone.utc) + timedelta(minutes=2):
        user = await refresh_access_token(user, db)
    return user.access_token


async def upload_food_log(food_log: Any, user: User, db: AsyncSession) -> dict[str, Any]:
    """
    Upload a single FoodLog to Fitbit.
    Returns the parsed Fitbit API response dict.
    Raises httpx.HTTPStatusError on non-2xx responses.
    """
    token = await _get_valid_token(user, db)
    meal_type_id = MEAL_TYPE_MAP.get((food_log.meal_type or "anytime").lower(), 6)

    payload: dict[str, Any] = {
        "date": food_log.log_date.strftime("%Y-%m-%d"),
        "foodName": food_log.food_name,
        "calories": int(food_log.calories or 0),
        "mealTypeId": meal_type_id,
        "unitId": DEFAULT_UNIT_ID,
        "amount": food_log.serving_amount or 1.0,
    }

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.fitbit_api_base}/-/foods/log.json",
            headers={"Authorization": f"Bearer {token}"},
            data=payload,
        )
        resp.raise_for_status()
        return resp.json()


def build_oauth_url(state: str) -> str:
    """Generate the Fitbit authorization URL to redirect the user to."""
    scopes = "nutrition profile"
    return (
        f"{settings.fitbit_auth_url}"
        f"?response_type=code"
        f"&client_id={settings.fitbit_client_id}"
        f"&redirect_uri={settings.fitbit_redirect_uri}"
        f"&scope={scopes.replace(' ', '%20')}"
        f"&state={state}"
    )


async def exchange_code_for_tokens(code: str) -> dict[str, Any]:
    """Exchange an authorization code for access + refresh tokens."""
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            settings.fitbit_token_url,
            headers={
                "Authorization": _basic_auth_header(),
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.fitbit_redirect_uri,
            },
        )
        resp.raise_for_status()
        return resp.json()


async def get_fitbit_profile(access_token: str) -> dict[str, Any]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{settings.fitbit_api_base}/-/profile.json",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        return resp.json()


async def get_or_create_user(token_data: dict[str, Any], db: AsyncSession) -> User:
    """
    Given a freshly-exchanged token response, upsert the User row.
    """
    profile = await get_fitbit_profile(token_data["access_token"])
    fitbit_user_id = token_data["user_id"]
    display_name = profile.get("user", {}).get("displayName")

    result = await db.execute(select(User).where(User.fitbit_user_id == fitbit_user_id))
    user = result.scalar_one_or_none()

    expires_at = datetime.now(tz=timezone.utc) + timedelta(seconds=token_data["expires_in"])

    if user is None:
        user = User(
            fitbit_user_id=fitbit_user_id,
            display_name=display_name,
            access_token=token_data["access_token"],
            refresh_token=token_data["refresh_token"],
            token_expires_at=expires_at,
        )
        db.add(user)
    else:
        user.access_token = token_data["access_token"]
        user.refresh_token = token_data["refresh_token"]
        user.token_expires_at = expires_at
        user.display_name = display_name
        db.add(user)

    await db.commit()
    await db.refresh(user)
    return user
