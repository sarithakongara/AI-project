# CareOps Navigator

CareOps Navigator is a Flask prototype for an explainable provider-directory assistant. It queries the free CMS NPPES NPI Registry API for live public provider records instead of using invented provider data.

## Why this project

This project is an original concept and implementation for working with public provider-directory data. It does not use production patient data or connect to a private payer system.

## Highlights

- Responsive chat workspace with recent conversation navigation
- Live provider lookup by NPI or first/last name
- Structured provider-search extraction with a rule-based fallback and optional LLM configuration
- Multiple public provider results with CMS source links
- Text-based PDF/TXT policy upload, chunking, embeddings, and pgvector retrieval
- Document list, duplicate protection, deletion, citations, and supporting excerpts
- Synthetic referral-readiness checklist with explicit administrative limitations
- Clarification questions for incomplete requests
- Mocked tests for extraction, validation, and multiple-result rendering
- Source link back to the CMS NPI Registry record
- Suggested prompts for fast discovery
- Client-side search across recent conversations
- Accessible controls, keyboard-friendly input, and mobile layout
- Zero-dependency static implementation that can be deployed with GitHub Pages

## Run locally

Install dependencies and run the Flask server:

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
python app.py
```

Start PostgreSQL with pgvector before using policy RAG:

```bash
docker compose up -d
```

Copy `.env.example` to `.env` and set `DATABASE_URL`. Without an embedding key, the app uses a clearly labeled zero-vector mock for local setup and tests; live semantic retrieval requires an embedding API key. If the embedding model or dimension changes, delete/recreate the vector index and re-ingest every document.

## Security baseline

- Set a strong `FLASK_SECRET_KEY`; never use the development fallback in production.
- Set `ADMIN_UPLOAD_TOKEN` to protect document upload and deletion. Send it as the `X-Admin-Token` header from an authenticated admin UI or gateway.
- Upload size and file extensions are restricted, filenames are sanitized, and errors do not expose exception details.
- Security response headers and a restrictive Content Security Policy are enabled.
- Chat requests have a simple per-IP rate limit. Use a shared rate limiter and authenticated users for production deployments.
- This demo has no user identity system. Do not upload patient data or deploy it publicly without authentication and document-level authorization.

Copy `.env.example` to `.env` if you want to configure an LLM. The current fallback works without credentials. `LLM_API_KEY`, `LLM_MODEL`, and `LLM_BASE_URL` are configuration points; never commit real secrets.

Run tests with `python -m pytest`.

Example questions:

- `Find cardiologists in Jacksonville, Florida`
- `Find provider 1003000126`
- `Find Dr. Jane Smith in FL`

The app routes provider questions to CMS and policy questions to uploaded documents. RAG answers include document/page citations and excerpts, and abstain when no indexed evidence exists. Uploaded PDFs must contain extractable text; scanned PDFs require OCR, which is not implemented. Documents are currently local-demo storage without multi-user authorization, so do not use sensitive data.

The referral checklist is synthetic and evaluates only whether five demo fields are present: member reference, service type, urgency, ordering provider, and preferred location. It does not determine coverage, authorization, credentialing, appointment availability, or actual scheduling readiness.

## Project structure

```text
carepath-chat/
├── app.py           # Flask routes and demo assistant logic
├── templates/index.html
├── static/styles.css
├── static/app.js
├── requirements.txt
└── README.md        # Portfolio documentation
```

## Next steps for a production build

1. Connect the composer to a secure backend orchestration service.
2. Add an authenticated provider directory and enterprise search adapters.
3. Replace demo responses with citations and policy-aware guardrails.
4. Add audit logging, analytics, and automated accessibility tests.

> The NPPES directory is public provider data. An NPI does not by itself validate licensure or credentialing. No patient information should be entered into this prototype.
