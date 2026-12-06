from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Consultation(Base):
    """Satu kali konsultasi: input pengguna + hasil pemrosesan model AI."""

    __tablename__ = "consultations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_name: Mapped[str | None] = mapped_column(String(100))
    age: Mapped[int | None] = mapped_column(Integer)
    gender: Mapped[str | None] = mapped_column(String(20))
    symptoms_text: Mapped[str] = mapped_column(Text, nullable=False)

    predicted_disease: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    recommended_poli: Mapped[str] = mapped_column(String(100), nullable=False)
    top3_result: Mapped[list] = mapped_column(JSONB, nullable=False)
    key_terms: Mapped[list] = mapped_column(JSONB, nullable=False)
    red_flags: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
