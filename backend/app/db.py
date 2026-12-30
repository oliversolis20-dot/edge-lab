"""Modelos. Predicciones y momios son de solo inserción: no hay ruta para editarlos ni borrarlos."""
import datetime as dt
from sqlalchemy import JSON, DateTime, Float, Integer, String, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from .config import settings
class Base(DeclarativeBase): pass
utc = lambda: dt.datetime.now(dt.timezone.utc)
class OddsSnapshot(Base):
    __tablename__ = "odds_snapshots"; __table_args__ = (UniqueConstraint("event_key","book","market","selection","line","price","read_at"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True); event_key: Mapped[str] = mapped_column(String(160), index=True); sport: Mapped[str] = mapped_column(String(12)); home: Mapped[str] = mapped_column(String(80)); away: Mapped[str] = mapped_column(String(80)); commence: Mapped[str] = mapped_column(String(32)); book: Mapped[str] = mapped_column(String(60)); market: Mapped[str] = mapped_column(String(20)); selection: Mapped[str] = mapped_column(String(8)); line: Mapped[float | None] = mapped_column(Float); price: Mapped[float] = mapped_column(Float); read_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utc, index=True); provider: Mapped[str] = mapped_column(String(30))
class Prediction(Base):
    __tablename__ = "predictions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True); event_key: Mapped[str] = mapped_column(String(160), unique=True); created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utc); starts_at: Mapped[str] = mapped_column(String(32)); model_version: Mapped[str] = mapped_column(String(20)); payload: Mapped[dict] = mapped_column(JSON)
class ApiKey(Base):
    __tablename__ = "api_keys"
    service: Mapped[str] = mapped_column(String(30), primary_key=True); secret: Mapped[str] = mapped_column(String(600)); updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utc, onupdate=utc)
class SourceStatus(Base):
    __tablename__ = "source_status"
    source: Mapped[str] = mapped_column(String(40), primary_key=True); state: Mapped[str] = mapped_column(String(20)); detail: Mapped[str] = mapped_column(String(300), default=""); updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utc, onupdate=utc)
class Usage(Base):
    __tablename__ = "usage"
    day: Mapped[str] = mapped_column(String(10), primary_key=True); service: Mapped[str] = mapped_column(String(30), primary_key=True); n: Mapped[int] = mapped_column(Integer, default=0)
url = settings().database_url.replace("postgres://", "postgresql+psycopg://").replace("postgresql://", "postgresql+psycopg://")
engine = create_engine(url, pool_pre_ping=True, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
Session = sessionmaker(engine, expire_on_commit=False)
