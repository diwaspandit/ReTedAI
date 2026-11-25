from fastapi import Depends, FastAPI

from shared.auth import CurrentUser, get_current_user

app = FastAPI(title="reTedAI Auth Service", version="0.1.0")


@app.get("/health")
@app.get("/auth/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "auth"}


@app.get("/auth/me")
def current_user(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Return the identity verified from the caller's Keycloak access token."""
    return user
