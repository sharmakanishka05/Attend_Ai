import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

logger = logging.getLogger("attendai.db")

db_url = settings.DATABASE_URL
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)

connect_args = {}
engine_kwargs = {}

if db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
else:
    # Cloud PostgreSQL (Render / Supabase / Neon) connection pooling
    engine_kwargs = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

try:
    engine = create_engine(db_url, connect_args=connect_args, **engine_kwargs)
    # Test connection
    with engine.connect() as conn:
        pass
    masked_url = db_url.split("@")[-1] if "@" in db_url else db_url
    logger.info(f"Database connection verified: {masked_url}")
except Exception as e:
    # A managed database may be retired independently of the web service (for
    # example after a free-tier expiry). Keep the attendance portal available
    # with its seeded roster instead of preventing the service from starting.
    # Deployments with a reachable DATABASE_URL continue to use PostgreSQL.
    logger.warning(
        "Could not connect to configured database (%s). "
        "Falling back to the local SQLite database: %s",
        db_url.split("@")[-1] if "@" in db_url else db_url,
        e,
    )
    db_url = "sqlite:///./attendai.db"
    # Alembic imports this module before it selects its connection URL. Keep
    # the setting in sync so migrations use the same resilient fallback.
    settings.DATABASE_URL = db_url
    connect_args = {"check_same_thread": False}
    engine = create_engine(db_url, connect_args=connect_args)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
