"""
Fitbit OAuth2 flow:
  GET /auth/fitbit/login   → redirect user to Fitbit
  GET /auth/fitbit/callback → exchange code, upsert user, return user_id
"""
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services import fitbit as fitbit_svc

router = APIRouter(prefix="/auth", tags=["auth"])

# In production use Redis / DB to persist state across processes
_pending_states: set[str] = set()


@router.get("/fitbit/login")
async def fitbit_login(source: str = Query(default="web")):
    prefix = "mobile:" if source == "mobile" else ""
    state = prefix + secrets.token_urlsafe(16)
    _pending_states.add(state)
    url = fitbit_svc.build_oauth_url(state)
    return RedirectResponse(url)


@router.get("/fitbit/callback")
async def fitbit_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    if state not in _pending_states:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")
    _pending_states.discard(state)

    try:
        token_data = await fitbit_svc.exchange_code_for_tokens(code)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Fitbit token exchange failed: {exc}") from exc

    user = await fitbit_svc.get_or_create_user(token_data, db)

    # If the OAuth flow was initiated from the mobile app (state includes the
    # "mobile:" prefix), redirect back via deep link so the app can capture the
    # user_id without a web page.
    if state.startswith("mobile:"):
        deep_link = (
            f"fitbitshim://auth"
            f"?user_id={user.id}"
            f"&fitbit_user_id={user.fitbit_user_id}"
            f"&display_name={user.display_name or ''}"
        )
        return RedirectResponse(deep_link)

    return {"user_id": user.id, "fitbit_user_id": user.fitbit_user_id, "display_name": user.display_name}
