"""Koneksi database PostgreSQL.

Isi DATABASE_URL di file .env (lokal) atau di Environment Variables Vercel (production):
- Lokal  : postgresql://postgres:PASSWORD@localhost:5432/triasehat
- Neon   : postgresql://USER:PASSWORD@ep-xxxx.aws.neon.tech/neondb?sslmode=require
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
# Bersihkan format salin-tempel dari dashboard Neon: DATABASE_URL=..., psql '...', tanda kutip.
if DATABASE_URL.startswith("DATABASE_URL="):
    DATABASE_URL = DATABASE_URL[len("DATABASE_URL="):].strip()
if DATABASE_URL.startswith("psql "):
    DATABASE_URL = DATABASE_URL[len("psql "):].strip()
DATABASE_URL = DATABASE_URL.strip("'\"").strip()
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL belum diisi. Salin .env.example menjadi .env lalu isi connection string PostgreSQL, "
        "misalnya postgresql://postgres:PASSWORD@localhost:5432/triasehat"
    )

# Neon / Heroku kadang memberi skema "postgres://" yang tidak dikenali SQLAlchemy 2.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]
if not DATABASE_URL.startswith("postgresql"):
    raise RuntimeError(
        "DATABASE_URL harus connection string PostgreSQL (diawali postgresql://), "
        f"tetapi diawali {DATABASE_URL[:12]!r}"
    )
# SQLAlchemy 2.1 memakai driver psycopg (v3) untuk "postgresql://"; project ini memakai psycopg2.
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len("postgresql://"):]

# NullPool: koneksi dibuka-tutup per request, aman untuk serverless (Vercel) maupun lokal.
engine = create_engine(DATABASE_URL, poolclass=NullPool, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


_initialized = False


def init_db():
    """Buat tabel kalau belum ada (aman dipanggil berkali-kali)."""
    global _initialized
    if _initialized:
        return
    from app import models  # noqa: F401  (registrasi tabel)

    Base.metadata.create_all(bind=engine)
    _initialized = True


def get_db():
    # Dipanggil juga di sini karena di serverless event startup tidak selalu dijalankan.
    init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
