from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy.orm import Session

from backend.apns import send_push
from backend.config import get_settings
from backend.db import get_session, init_schema
from backend.heroes import list_heroes
from backend.recommend import recommend
from backend.schemas import HeroOut, RecommendRequest, RecommendResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_schema()
    yield


app = FastAPI(title="LOLM Pick Advisor API", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/heroes", response_model=list[HeroOut])
def heroes(session: Session = Depends(get_session)) -> list[dict]:
    return list_heroes(session)


@app.post("/picks/recommend", response_model=RecommendResponse)
def picks_recommend(
    req: RecommendRequest,
    session: Session = Depends(get_session),
) -> RecommendResponse:
    settings = get_settings()
    recs = recommend(
        session,
        enemy_hero_ids=req.enemy_heroes,
        role=req.role,
        tier=req.tier or settings.default_tier,
        w_counter=settings.weight_counter,
        w_winrate=settings.weight_winrate,
        limit=req.limit or settings.default_limit,
    )
    push_sent = send_push(settings, device_token=req.device_token, recommendations=recs)
    return RecommendResponse(recommendations=recs, push_sent=push_sent)
