# CareOps Navigator

CareOps Navigator is a Flask prototype for an explainable provider-directory assistant. It queries the free CMS NPPES NPI Registry API for live public provider records instead of using invented provider data.

## Why this project

This project is an original concept and implementation for working with public provider-directory data. It does not use production patient data or connect to a private payer system.

## Highlights

- Responsive chat workspace with recent conversation navigation
- Live provider lookup by NPI or first/last name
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
