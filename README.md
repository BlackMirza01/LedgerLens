# LedgerLens

Small invoice desk for Bottega Demo: upload PDF/JPG/PNG/XML, extract what we can, validate, catch dupes, park shaky ones in a review queue, then categorise and (when the amount is chunky) ask an approver.

No cloud OCR — FatturaPA XML is parsed for real; everything else goes through a deterministic mock extractor.

## Run

```bash
cd projects/02-LedgerLens

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cd backend
python -m app.seed
uvicorn app.main:app --reload --port 8102
```

In another shell:

```bash
cd projects/02-LedgerLens/frontend
npm install
npm run dev
```

- API: http://127.0.0.1:8102  (docs at `/docs`)
- UI:  http://127.0.0.1:5202

Login: `bookkeeper@bottega.local` / `password123`  
Also: `approver@bottega.local`, `admin@bottega.local` (same password).

## Tests

```bash
cd projects/02-LedgerLens/backend
pytest -q
```

## Layout

```
backend/app/          FastAPI + SQLAlchemy
backend/fixtures/     sample FatturaPA + text invoices
frontend/             React + Vite
uploads/              stored files (gitignored-ish)
```

## About the code

This project was made with AI assistance. All fixing and code review was done by me ([BlackMirza01](https://github.com/BlackMirza01)).
