# LedgerLens

Small invoice desk for Bottega Demo: upload PDF/JPG/PNG/XML, extract what we can, validate, catch dupes, park shaky ones in a review queue, then categorise and (when the amount is chunky) ask an approver.

No cloud OCR — FatturaPA XML is parsed for real; everything else goes through a deterministic mock extractor.

## Challenges and fixes

After the first version, the project went through a round of review, fixes and testing. The commit history shows each step.

| Problem | Fix |
|---|---|
| Keys and demo passwords were in the source code | They come from `.env`, and the app won't start without a strong secret key |
| Login attempts were not limited | 5 failures per 15 minutes are allowed for each address and email |
| Invoice XML parsing was open to XXE attacks | External entities and network access are blocked |
| Upload size was not capped | Uploads are limited to 10 MB |
| Token handling relied on `python-jose` | It moved to `PyJWT` |
| Uploaders and approvers had too much control over invoices | Nobody approves their own upload, and approvers can't change amounts |
| Approved documents could still be changed | They are locked against edits, rejection and reprocessing |
| Decisions and edits needed a trail | Edits, approvals and rejections go to an audit log |
| The seed script crashed on Windows when output was redirected | The crash is fixed |
| Some packages had known vulnerabilities | They were updated |

**Testing**

- 27 automated backend tests pass, including new ones for these fixes.
- The app was started from a clean copy, then checked for page loading, login, rejected wrong passwords and API responses.
- GitHub Actions runs linting, tests, dependency audits and a secret scan on every push.

## Run

```bash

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
cd frontend
npm install
npm run dev
```

- API: http://127.0.0.1:8102  (docs at `/docs`)
- UI:  http://127.0.0.1:5202

Demo users: `bookkeeper@`, `approver@`, `admin@bottega.local`. The seed step prints their shared password (or set `LEDGERLENS_DEMO_PASSWORD`).

## Tests

```bash
cd backend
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
make check     # ruff, tests, bandit, pip-audit, frontend build
```

CI runs the same checks on every push and pull request, plus a secret scan with gitleaks. To run the linters before each commit: `pip install pre-commit && pre-commit install`.
