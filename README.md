# CareOps Navigator

CareOps Navigator is a Flask prototype for an explainable provider-directory assistant. It queries the free CMS NPPES NPI Registry API for live public provider records instead of using invented provider data.

## Why this project

This project is an original concept and implementation for working with public provider-directory data. It does not use production patient data or connect to a private payer system.

## Highlights

- Responsive chat workspace with recent conversation navigation
- Live provider lookup by NPI or first/last name
- Structured provider-search extraction with a rule-based fallback and optional LLM configuration
- Multiple public provider results with CMS source links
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

Copy `.env.example` to `.env` if you want to configure an LLM. The current fallback works without credentials. `LLM_API_KEY`, `LLM_MODEL`, and `LLM_BASE_URL` are configuration points; never commit real secrets.

Run tests with `python -m pytest`.

Example questions:

- `Find cardiologists in Jacksonville, Florida`
- `Find provider 1003000126`
- `Find Dr. Jane Smith in FL`

The app queries the CMS NPPES public API. It does not infer insurance acceptance, appointment availability, licensure, credentialing, or patient information from an NPI record. Future RAG, evaluation, and referral-checklist phases are intentionally not implemented.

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
