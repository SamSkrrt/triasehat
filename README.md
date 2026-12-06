# TriaSehat: Triage Gejala Berbasis AI

Website FastAPI + Jinja2 yang membaca keluhan pasien (teks bebas, bahasa Inggris), memprediksi
**top-3 dugaan penyakit** dengan model NLP, menjelaskan **kata kunci** yang memengaruhi keputusan AI,
dan memberi **rekomendasi poli** rujukan. Semua hasil disimpan di PostgreSQL.

UAS TIH07 Pemrograman Web Framework (Python), bidang **Kesehatan**.

## Struktur project

```
├── api/index.py              # entry point Vercel
├── app/
│   ├── main.py               # routes FastAPI (Home, Contact, Predict, Result, History, Delete)
│   ├── database.py           # koneksi PostgreSQL (lokal atau Neon)
│   ├── models.py             # tabel consultations (SQLAlchemy)
│   ├── predictor.py          # load model, top-3, penjelasan kata, deteksi tanda bahaya
│   ├── text_utils.py         # preprocessing teks (dipakai notebook & website)
│   ├── ml/                   # triage_model.joblib + metrics.json (hasil training)
│   ├── data/                 # diseases.json (penyakit → poli), team.json (Contact Us)
│   ├── templates/            # Jinja2
│   └── static/               # css, js, img (grafik evaluasi)
├── data/Symptom2Disease.csv  # dataset
├── notebooks/training.ipynb  # Soal 1: preprocessing, training, evaluasi, simpan model
├── database/
│   ├── triasehat_db.sql      # file .sql PostgreSQL: tabel + 10 data contoh
│   └── export_sql.py         # generator file .sql dari database aktif
├── requirements.txt          # dependency website (Vercel)
├── requirements-dev.txt      # + pandas, matplotlib, jupyter untuk notebook
└── vercel.json
```

## Menjalankan di lokal

Butuh PostgreSQL (di laptop ini sudah ada PostgreSQL 19).

1. Buat database `triasehat`, lalu import `database/triasehat_db.sql`:
   - **pgAdmin**: klik kanan *Databases* → *Create* → *Database…* → nama `triasehat`.
     Lalu klik database `triasehat` → *Query Tool* → buka `database/triasehat_db.sql` → *Execute* (F5).
   - **psql**:
     ```powershell
     & "C:\Program Files\PostgreSQL\19\bin\createdb.exe" -U postgres triasehat
     & "C:\Program Files\PostgreSQL\19\bin\psql.exe" -U postgres -d triasehat -f database/triasehat_db.sql
     ```
2. Salin `.env.example` menjadi `.env`, isi password PostgreSQL kamu:
   ```
   DATABASE_URL=postgresql://postgres:PASSWORD_KAMU@localhost:5432/triasehat
   ```
3. Install dependency dan jalankan:
   ```powershell
   python -m pip install -r requirements-dev.txt
   python -m uvicorn app.main:app --reload
   ```

Buka http://localhost:8000. Kalau tabel belum ada, aplikasi membuatnya otomatis saat request pertama.

## Training ulang model

Buka `notebooks/training.ipynb` lalu *Run All*. Notebook akan menimpa `app/ml/triage_model.joblib`,
`app/ml/metrics.json`, dan gambar di `app/static/img/`. Halaman Home membaca metrik langsung dari file itu.

> Versi `scikit-learn` di `requirements.txt` **harus sama** dengan versi saat training (lihat `metrics.json`).

## Database (Neon PostgreSQL)

1. Buat project di Neon, salin *connection string* (`postgresql://...?sslmode=require`).
2. Isi ke `.env` (lokal) dan ke Environment Variables Vercel dengan nama `DATABASE_URL`.
3. Tabel `consultations` dibuat otomatis saat request pertama. Bisa juga jalankan `database/triasehat_db.sql` di SQL Editor Neon untuk mengisi data contoh.

## Deploy ke Vercel

1. Push project ke GitHub (file `.env` dan `*.db` sudah di-ignore).
2. Import repo di Vercel → Framework Preset: **Other**.
3. Tambahkan env `DATABASE_URL` → Deploy.

Semua request diarahkan ke `api/index.py` (lihat `vercel.json`); folder `app/` ikut dibundel.

## Export file .sql untuk pengumpulan

Setelah data di database sudah sesuai (misalnya setelah rekam video demo):

```powershell
python database/export_sql.py
```

atau pakai pg_dump bawaan PostgreSQL:

```powershell
& "C:\Program Files\PostgreSQL\19\bin\pg_dump.exe" -U postgres -d triasehat --no-owner -f database/triasehat_db.sql
```

## Fitur

| Halaman | Isi |
|---|---|
| `/` Home | Tujuan website, info dataset, detail model (pipeline, perbandingan 4 algoritma, metrik, confusion matrix, F1 per penyakit, keterbatasan) |
| `/predict` | Form keluhan + data pasien opsional → **Create** (simpan input + hasil AI) |
| `/result/{id}` | Dugaan utama, keyakinan, top-3, poli rujukan, kata kunci di-highlight, alasan AI, peringatan IGD |
| `/history` | **Read** semua data + grafik Chart.js + pencarian/filter; tombol **Delete** dengan konfirmasi |
| `/contact` | Contact Us (edit `app/data/team.json`) |

## Hasil model

Logistic Regression (TF-IDF unigram+bigram), dipilih berdasarkan F1-macro cross-validation tertinggi:
accuracy test **94,8%**, F1-macro **95,0%**, top-3 accuracy **99,6%** (231 data uji, setelah 47 duplikat dibuang).
