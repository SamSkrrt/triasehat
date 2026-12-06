"""TriaSehat: website triage gejala berbasis AI (FastAPI + Jinja2 + PostgreSQL)."""
import json
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import predictor
from app.database import get_db
from app.models import Consultation

BASE = Path(__file__).resolve().parent

EXAMPLES = [
    "I have a high fever that started suddenly, strong pain behind my eyes, and my joints and muscles ache badly.",
    "It burns when I urinate, I need to pee very often, and my urine looks cloudy with a strong smell.",
    "I have red, itchy patches on my elbows and knees covered with silvery scales that keep peeling.",
    "There is a burning feeling in my chest after eating, a sour taste in my mouth and I burp a lot.",
    "I am always thirsty, I urinate frequently, I feel tired all the time and my cuts heal very slowly.",
    "My skin and the whites of my eyes have turned yellow, my urine is dark and I feel itchy and tired.",
    "The veins in my legs are swollen, twisted and blue, and my legs feel heavy and cramp after standing.",
    "I have frequent headaches with blurred vision, things look distorted, and I get acidity and indigestion after meals.",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    predictor.get_model()  # load model sekali saat start (tabel dibuat lewat get_db)
    yield


app = FastAPI(title="TriaSehat", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")
def fmt_pct(v, d: int = 1) -> str:
    """0.948 -> '94,8%' (format angka Indonesia)."""
    return f"{float(v) * 100:.{d}f}".replace(".", ",") + "%"


def fmt_num(v) -> str:
    """7186 -> '7.186'."""
    return f"{int(v):,}".replace(",", ".")


def fmt_dec(v, d: int = 1) -> str:
    return f"{float(v):.{d}f}".replace(".", ",")


templates.env.filters["pct"] = fmt_pct
templates.env.filters["num"] = fmt_num
templates.env.filters["dec"] = fmt_dec
templates.env.filters["slipno"] = lambda i: f"TS-{int(i):04d}"

WIB = timezone(timedelta(hours=7))


def to_wib(dt: datetime | None, fmt: str = "%d %b %Y, %H:%M") -> str:
    if dt is None:
        return "-"
    if dt.tzinfo is None:  # jaga-jaga kalau nilai datang tanpa zona waktu (anggap UTC)
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(WIB).strftime(fmt) + " WIB"


templates.env.filters["wib"] = to_wib


def render(request: Request, name: str, status_code: int = 200, **ctx):
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)


HERO_TEXT = EXAMPLES[1]


@lru_cache
def hero_preview() -> dict:
    """Contoh surat di hero Beranda, dihitung langsung oleh model (bukan data karangan)."""
    r = predictor.predict(HERO_TEXT)
    return {
        **r,
        "info": predictor.disease_info(r["predicted_disease"]),
        "segments": predictor.highlight_segments(HERO_TEXT, r["key_terms"]),
    }


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return render(
        request, "home.html", active="home", hero=hero_preview(),
        metrics=predictor.get_metrics(), diseases=predictor.get_diseases(),
    )


@app.get("/contact", response_class=HTMLResponse)
def contact(request: Request):
    team = json.loads((BASE / "data" / "team.json").read_text(encoding="utf-8"))
    return render(request, "contact.html", active="contact", team=team)


@app.get("/predict", response_class=HTMLResponse)
def predict_form(request: Request):
    return render(request, "predict.html", active="predict", examples=EXAMPLES, form={}, errors=[])


@app.post("/predict")
def predict_submit(
    request: Request,
    symptoms: str = Form(""),
    patient_name: str = Form(""),
    age: str = Form(""),
    gender: str = Form(""),
    db: Session = Depends(get_db),
):
    form = {"symptoms": symptoms, "patient_name": patient_name, "age": age, "gender": gender}
    symptoms = symptoms.strip()
    errors = []
    if len(symptoms) < 15:
        errors.append("Deskripsi keluhan minimal 15 karakter.")
    if len(symptoms) > 1000:
        errors.append("Deskripsi keluhan maksimal 1000 karakter.")
    age_val = None
    if age.strip():
        if not age.strip().isdigit() or not 0 < int(age) <= 120:
            errors.append("Umur harus angka 1–120.")
        else:
            age_val = int(age)
    if gender and gender not in ("Laki-laki", "Perempuan"):
        errors.append("Jenis kelamin tidak valid.")
    if errors:
        return render(request, "predict.html", status_code=422, active="predict",
                      examples=EXAMPLES, form=form, errors=errors)

    result = predictor.predict(symptoms)

    # CREATE: simpan input pengguna + hasil AI ke database
    row = Consultation(
        patient_name=patient_name.strip()[:100] or None,
        age=age_val,
        gender=gender or None,
        symptoms_text=symptoms,
        predicted_disease=result["predicted_disease"],
        confidence=result["confidence"],
        recommended_poli=result["recommended_poli"],
        top3_result=result["top3"],
        key_terms=result["key_terms"],
        red_flags=result["red_flags"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return RedirectResponse(f"/result/{row.id}?new=1", status_code=303)


@app.get("/result/{cid}", response_class=HTMLResponse)
def result_detail(request: Request, cid: int, db: Session = Depends(get_db)):
    row = db.get(Consultation, cid)
    if not row:
        raise HTTPException(404, "Data konsultasi tidak ditemukan")
    # Peringatan dihitung ulang dari teks (tidak disimpan di DB).
    warnings = predictor.predict(row.symptoms_text)["warnings"]
    return render(
        request, "result.html", active="predict", row=row,
        info=predictor.disease_info(row.predicted_disease),
        segments=predictor.highlight_segments(row.symptoms_text, row.key_terms),
        warnings=warnings, is_new=request.query_params.get("new") == "1",
    )


@app.get("/history", response_class=HTMLResponse)
def history(request: Request, db: Session = Depends(get_db)):
    # READ: tampilkan seluruh data yang tersimpan
    rows = db.scalars(select(Consultation).order_by(Consultation.created_at.desc(),
                                                    Consultation.id.desc())).all()
    names = {k: v["name_id"] for k, v in predictor.get_diseases().items()}
    by_disease = Counter(names.get(r.predicted_disease, r.predicted_disease) for r in rows)
    by_poli = Counter(r.recommended_poli for r in rows)
    avg_conf = sum(r.confidence for r in rows) / len(rows) if rows else 0
    return render(
        request, "history.html", active="history", rows=rows, names=names,
        chart={"disease": by_disease.most_common(), "poli": by_poli.most_common()},
        stats={"total": len(rows), "avg_conf": avg_conf,
               "red_flags": sum(1 for r in rows if r.red_flags)},
        deleted=request.query_params.get("deleted"),
    )


@app.post("/history/{cid}/delete")
def delete_consultation(cid: int, db: Session = Depends(get_db)):
    # DELETE: hapus satu data dari database
    row = db.get(Consultation, cid)
    if not row:
        raise HTTPException(404, "Data konsultasi tidak ditemukan")
    db.delete(row)
    db.commit()
    return RedirectResponse("/history?deleted=1", status_code=303)


@app.exception_handler(404)
async def not_found(request: Request, exc):
    detail = getattr(exc, "detail", None)
    if not detail or detail == "Not Found":
        detail = "Halaman tidak ditemukan"
    return render(request, "404.html", status_code=404, active="", detail=detail)
