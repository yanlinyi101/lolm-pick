from fastapi import Depends, FastAPI
from sqlalchemy.orm import Session

from backend.db import get_session
from backend.heroes import list_heroes
from backend.schemas import HeroOut

app = FastAPI(title="LOLM Pick Advisor API", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/heroes", response_model=list[HeroOut])
def heroes(session: Session = Depends(get_session)) -> list[dict]:
    return list_heroes(session)
