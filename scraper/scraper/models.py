from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from scraper.db import Base


class Hero(Base):
    __tablename__ = "heroes"

    hero_id: Mapped[str] = mapped_column(String, primary_key=True)
    name_zh: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String, default="")
    alias: Mapped[str] = mapped_column(String, default="")
    roles: Mapped[list] = mapped_column(JSON, default=list)
    lanes: Mapped[list] = mapped_column(JSON, default=list)
    avatar_url: Mapped[str] = mapped_column(String, default="")
    wildrift_slug: Mapped[str] = mapped_column(String, default="")


class HeroStat(Base):
    __tablename__ = "hero_stats"

    hero_id: Mapped[str] = mapped_column(String, primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    tier: Mapped[int] = mapped_column(Integer, primary_key=True)
    stat_date: Mapped[date] = mapped_column(Date, primary_key=True)
    win_rate: Mapped[float] = mapped_column(Float)
    pick_rate: Mapped[float] = mapped_column(Float)
    ban_rate: Mapped[float] = mapped_column(Float)


class CounterMatchup(Base):
    __tablename__ = "counter_matchups"

    hero_id: Mapped[str] = mapped_column(String, primary_key=True)
    counter_id: Mapped[str] = mapped_column(String, primary_key=True)
    win_rate: Mapped[float] = mapped_column(Float)
    sample_size: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
