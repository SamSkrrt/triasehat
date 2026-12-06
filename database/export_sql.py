r"""Export tabel consultations ke file .sql (PostgreSQL) untuk dikumpulkan.

Jalankan dari root project:
    python database/export_sql.py

Membaca dari database PostgreSQL di DATABASE_URL (.env), lokal maupun Neon.
Alternatif dengan pg_dump bawaan PostgreSQL:
    & "C:\Program Files\PostgreSQL\19\bin\pg_dump.exe" -U postgres -d triasehat --no-owner -f database/triasehat_db.sql
"""
import json
import sys
from datetime import timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Consultation  # noqa: E402

OUT = ROOT / "database" / "triasehat_db.sql"

HEADER = """-- =====================================================================
-- TriaSehat: database hasil pemrosesan AI (PostgreSQL)
--
-- Cara pakai:
--   1. Buat database kosong bernama triasehat (pgAdmin: Databases > Create,
--      atau psql: CREATE DATABASE triasehat;)
--   2. Jalankan file ini di database tersebut
--      pgAdmin : klik database triasehat > Query Tool > buka file ini > Execute (F5)
--      psql    : psql -U postgres -d triasehat -f triasehat_db.sql
-- =====================================================================

BEGIN;

DROP TABLE IF EXISTS consultations;

CREATE TABLE consultations (
    id                 SERIAL PRIMARY KEY,
    patient_name       VARCHAR(100),
    age                INTEGER,
    gender             VARCHAR(20),
    symptoms_text      TEXT NOT NULL,
    predicted_disease  VARCHAR(100) NOT NULL,
    confidence         DOUBLE PRECISION NOT NULL,
    recommended_poli   VARCHAR(100) NOT NULL,
    top3_result        JSONB NOT NULL,
    key_terms          JSONB NOT NULL,
    red_flags          JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_consultations_predicted_disease ON consultations (predicted_disease);

COMMENT ON TABLE consultations IS 'Input keluhan pengguna beserta hasil prediksi model AI TriaSehat';
COMMENT ON COLUMN consultations.symptoms_text IS 'Keluhan yang ditulis pengguna (bahasa Inggris)';
COMMENT ON COLUMN consultations.predicted_disease IS 'Label penyakit dengan peluang tertinggi dari model';
COMMENT ON COLUMN consultations.confidence IS 'Peluang dugaan utama, 0 sampai 1';
COMMENT ON COLUMN consultations.recommended_poli IS 'Poli rujukan untuk dugaan utama';
COMMENT ON COLUMN consultations.top3_result IS 'Tiga dugaan teratas beserta peluang dan poli (JSON)';
COMMENT ON COLUMN consultations.key_terms IS 'Kata yang paling memengaruhi keputusan model (JSON)';
COMMENT ON COLUMN consultations.red_flags IS 'Tanda bahaya yang terdeteksi dari keluhan (JSON)';
"""

COLS = ("id, patient_name, age, gender, symptoms_text, predicted_disease, confidence, "
        "recommended_poli, top3_result, key_terms, red_flags, created_at")


def lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (list, dict)):
        return lit(json.dumps(v, ensure_ascii=False)) + "::jsonb"
    return "'" + str(v).replace("'", "''") + "'"


def build_sql(rows: list[dict]) -> str:
    lines = [HEADER, f"-- Data: {len(rows)} baris"]
    for r in rows:
        vals = [r[c.strip()] for c in COLS.split(",")]
        lines.append(f"INSERT INTO consultations ({COLS}) VALUES\n    ({', '.join(lit(v) for v in vals)});")
    lines.append("\n-- Lanjutkan nomor id setelah data contoh")
    lines.append("SELECT setval(pg_get_serial_sequence('consultations', 'id'), "
                 "COALESCE((SELECT MAX(id) FROM consultations), 1), "
                 "(SELECT COUNT(*) > 0 FROM consultations));")
    lines.append("\nCOMMIT;\n")
    return "\n".join(lines)


def main():
    init_db()
    with SessionLocal() as db:
        objs = db.scalars(select(Consultation).order_by(Consultation.id)).all()
    rows = []
    for o in objs:
        ts = o.created_at if o.created_at.tzinfo else o.created_at.replace(tzinfo=timezone.utc)
        rows.append({
            "id": o.id, "patient_name": o.patient_name, "age": o.age, "gender": o.gender,
            "symptoms_text": o.symptoms_text, "predicted_disease": o.predicted_disease,
            "confidence": o.confidence, "recommended_poli": o.recommended_poli,
            "top3_result": o.top3_result, "key_terms": o.key_terms, "red_flags": o.red_flags or [],
            "created_at": ts.isoformat(),
        })
    OUT.write_text(build_sql(rows), encoding="utf-8")
    print(f"Tersimpan: {OUT.relative_to(ROOT)} ({len(rows)} baris)")


if __name__ == "__main__":
    main()
