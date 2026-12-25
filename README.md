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
cp .env.example .env   # then set LEDGERLENS_SECRET_KEY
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

Demo users: `bookkeeper@`, `approver@`, `admin@bottega.local`. The seed step prints their shared password (or set `LEDGERLENS_DEMO_PASSWORD`).

## Tests

```bash
cd projects/02-LedgerLens/backend
pytest -q
```

## Approval rules

- Invoices over the approval threshold wait for an approver; an approver cannot approve a document they uploaded.
- Only bookkeepers (and admins) edit invoice fields. Approved documents are locked: no edits, rejects or reprocessing.
- Edits, approvals and rejections are written to the `ledgerlens.audit` log.
- Failed logins are throttled per client address and email. Uploads are capped at 10 MB (`LEDGERLENS_MAX_UPLOAD_BYTES`).

## Layout

```
backend/app/          FastAPI + SQLAlchemy
backend/fixtures/     sample FatturaPA + text invoices
frontend/             React + Vite
uploads/              stored files (gitignored-ish)
```

## Development

```bash
make install   # Python dev tools and frontend dependencies
make check     # ruff, tests, bandit, pip-audit, frontend lint and build
```

CI runs the same checks on every push and pull request, plus a secret scan with gitleaks. To run the linters before each commit: `pip install pre-commit && pre-commit install`.

## About the code

This project was made with AI assistance. All fixing and code review was done by me ([BlackMirza01](https://github.com/BlackMirza01)).
