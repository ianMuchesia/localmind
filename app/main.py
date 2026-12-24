"""LOCALMIND's door: creates the app and connects the routes."""
from fastapi import Depends, FastAPI

from app.api import chat
from app.api.auth import check_key

app = FastAPI(title="LOCALMIND")
app.include_router(chat.router, dependencies=[Depends(check_key)])


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}