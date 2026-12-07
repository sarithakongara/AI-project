from datetime import datetime
import json
import re
import os
import secrets
import time
from dataclasses import dataclass, asdict
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from flask import Flask, jsonify, render_template, request
from werkzeug.utils import secure_filename
from rag import ingest_document, list_documents, delete_document, retrieve_chunks

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_urlsafe(32)
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_BYTES", "5242880")) + 1024 * 20
RATE_LIMIT = {}

@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    return response

@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"error": "The upload is too large."}), 413

def require_document_admin():
    configured_token = os.getenv("ADMIN_UPLOAD_TOKEN")
    if configured_token and not secrets.compare_digest(request.headers.get("X-Admin-Token", ""), configured_token):
        return jsonify({"error": "Document management requires administrator access."}), 403
    return None

def rate_limited() -> bool:
    key = request.remote_addr or "unknown"
    now = time.time()
    recent = [stamp for stamp in RATE_LIMIT.get(key, []) if now - stamp < 60]
    RATE_LIMIT[key] = recent + [now]
    return len(RATE_LIMIT[key]) > int(os.getenv("RATE_LIMIT_PER_MINUTE", "30"))

@dataclass
class SearchIntent:
    npi: str | None = None
    provider_name: str | None = None
    specialty: str | None = None
    city: str | None = None
    state: str | None = None
    zip_code: str | None = None
    clarification: str | None = None

STATE_NAMES = {"florida": "FL", "california": "CA", "texas": "TX", "georgia": "GA", "new york": "NY"}
SPECIALTY_ALIASES = {
    "cardiologist": "Cardiovascular Disease",
    "cardiology": "Cardiovascular Disease",
    "dermatologist": "Dermatology",
    "dermatology": "Dermatology",
    "neurologist": "Neurology",
    "neurology": "Neurology",
    "pediatrician": "Pediatrics",
    "pediatrics": "Pediatrics",
}

REFERRAL_FIELDS = {
    "member_id": ("member", "member id", "member_id"),
    "service": ("service", "specialty", "reason for referral", "referral reason"),
    "urgency": ("urgency", "priority", "routine", "urgent"),
    "referring_provider": ("referring provider", "referrer", "referring doctor"),
    "destination": ("destination", "location", "facility", "where to send"),
    "authorization": ("authorization", "auth number", "prior auth"),
}

def referral_checklist(message: str) -> dict:
    """Evaluate only synthetic, explicitly supplied referral fields."""
    lower = message.lower()
    present = [field for field, aliases in REFERRAL_FIELDS.items() if any(alias in lower for alias in aliases)]
    missing = [field for field in REFERRAL_FIELDS if field not in present]
    if not present:
        return {"message": "I can check a synthetic referral checklist. Include labeled fields such as member ID, service, urgency, referring provider, destination, and authorization.", "checklist": [], "missing": list(REFERRAL_FIELDS), "ready": False, "activity": ["Routed to synthetic referral checklist", "No referral fields detected"]}
    checklist = [{"field": field.replace("_", " ").title(), "status": "present" if field in present else "missing"} for field in REFERRAL_FIELDS]
    return {"message": "The synthetic referral checklist is complete." if not missing else "The synthetic referral is not ready for the demo scheduling step.", "checklist": checklist, "missing": missing, "ready": not missing, "activity": ["Routed to synthetic referral checklist", f"Found {len(present)} of {len(REFERRAL_FIELDS)} required demo fields", "Did not infer coverage, authorization, availability, or clinical suitability"]}

def extract_intent(message: str) -> SearchIntent:
    npi = re.search(r"\b\d{10}\b", message)
    zip_code = re.search(r"\b\d{5}(?:-\d{4})?\b", message)
    lower = message.lower()
    state = next((abbr for name, abbr in STATE_NAMES.items() if name in lower), None)
    city_match = re.search(r"(?:in|near)\s+([A-Za-z .'-]+?)(?:,\s*(?:Florida|California|Texas|Georgia|New York)|\?|$)", message, re.I)
    specialty_match = re.search(r"\b(cardiolog(?:ist|y|ists)|dermatolog(?:ist|y|ists)|pediatric(?:ian|s)?|neurolog(?:ist|y|ists)|orthopedic(?:s)?)\b", message, re.I)
    name_match = re.search(r"(?:provider|doctor|dr\.?)\s+([A-Za-z]+\s+[A-Za-z]+)", message, re.I)
    specialty = specialty_match.group(1) if specialty_match else None
    specialty = specialty.removesuffix("s") if specialty else None
    intent = SearchIntent(npi.group() if npi else None, name_match.group(1) if name_match else None, specialty, city_match.group(1).strip(" ,.") if city_match else None, state, zip_code.group() if zip_code else None)
    if not any(asdict(intent).values()): intent.clarification = "Please provide an NPI, provider name, specialty, city, state, or ZIP code."
    return intent

def lookup_npi(message: str):
    """Query the free CMS NPPES API using an NPI or a name from the prompt."""
    intent = extract_intent(message)
    if intent.clarification: return []
    params = {"version": "2.1", "limit": "10"}
    npi = re.search(r"\b\d{10}\b", message)
    if npi:
        params["number"] = npi.group()
    elif intent.provider_name:
        parts = intent.provider_name.split()
        params["first_name"] = parts[0]
        params["last_name"] = parts[-1]
    elif not (intent.specialty or intent.city or intent.state or intent.zip_code):
        words = re.findall(r"[A-Za-z]+", message)
        ignored = {"find", "provider", "look", "lookup", "search", "for", "doctor", "dr", "npi"}
        names = [word for word in words if word.lower() not in ignored]
        if names:
            params["first_name"] = names[0]
            if len(names) > 1: params["last_name"] = names[-1]
    if intent.specialty: params["taxonomy_description"] = SPECIALTY_ALIASES.get(intent.specialty.lower(), intent.specialty)
    if intent.city: params["city"] = intent.city
    if intent.state: params["state"] = intent.state
    if intent.zip_code: params["postal_code"] = intent.zip_code
    url = "https://npiregistry.cms.hhs.gov/api/?" + urlencode(params)
    request = Request(url, headers={"User-Agent": "CareOps-Navigator/1.0"})
    with urlopen(request, timeout=8) as response:
        return json.load(response).get("results", [])


def answer_for(message: str):
    try:
        results = lookup_npi(message)
    except Exception as exc:
        return {"message": "The public provider directory is temporarily unavailable. Please try again.", "activity": ["Parsed the provider search", "Could not reach the CMS NPI Registry", "No provider data was invented"], "error": str(exc)}
    if not results:
        return {"message": "No matching public NPI record was found. Try a 10-digit NPI or a provider first and last name.", "activity": ["Parsed the provider search", "Queried the CMS NPI Registry", "No matching public record returned"]}
    providers = []
    for item in results:
        basic = item.get("basic", {})
        address = next((a for a in item.get("addresses", []) if a.get("address_purpose") == "LOCATION"), item.get("addresses", [{}])[0])
        taxonomy = next((t.get("desc") for t in item.get("taxonomies", []) if t.get("primary")), "Specialty not listed")
        name = basic.get("name", " ".join(filter(None, [basic.get("first_name"), basic.get("last_name")]))).title()
        location = ", ".join(filter(None, [address.get("city"), address.get("state")]))
        providers.append({"name": name, "npi": item.get("number"), "specialty": taxonomy, "location": location or "Not listed", "source": f"https://npiregistry.cms.hhs.gov/registry/provider-view/{item.get('number')}"})
    return {"message": f"Found {len(providers)} public provider record(s).", "providers": providers, "activity": ["Extracted provider-search fields", "Queried the CMS NPI Registry", "Returned public records without inferring availability or credentialing"]}


@app.get("/")
def home():
    return render_template("index.html")

@app.get("/api/documents")
def documents():
    try: return jsonify({"documents": list_documents()})
    except Exception as exc: return jsonify({"error": "Document storage is unavailable. Start PostgreSQL with Docker Compose.", "detail": str(exc)}), 503

@app.post("/api/documents")
def upload_document():
    denied = require_document_admin()
    if denied: return denied
    uploaded = request.files.get("file")
    max_bytes = int(os.getenv("MAX_UPLOAD_BYTES", "5242880"))
    if not uploaded or not uploaded.filename: return jsonify({"error": "Choose a PDF or TXT file."}), 400
    filename = secure_filename(uploaded.filename)
    if not filename.lower().endswith((".pdf", ".txt")): return jsonify({"error": "Only text-based PDF and TXT files are supported."}), 400
    data = uploaded.read(max_bytes + 1)
    if len(data) > max_bytes: return jsonify({"error": "The document exceeds the configured upload limit."}), 413
    try: return jsonify(ingest_document(filename, data)), 201
    except ValueError as exc: return jsonify({"error": str(exc)}), 400
    except Exception: return jsonify({"error": "Document ingestion failed. Check PostgreSQL and embedding configuration."}), 503

@app.delete("/api/documents/<document_id>")
def remove_document(document_id):
    denied = require_document_admin()
    if denied: return denied
    try: delete_document(document_id); return jsonify({"deleted": document_id})
    except Exception: return jsonify({"error": "Could not delete the document."}), 503

@app.post("/api/referrals/check")
def check_referral():
    """Evaluate a synthetic administrative referral checklist only."""
    payload = request.get_json(silent=True) or {}
    required = {
        "member_reference": "Member reference",
        "service_type": "Service type",
        "urgency": "Urgency",
        "ordering_provider": "Ordering provider",
        "preferred_location": "Preferred location",
    }
    missing = [label for key, label in required.items() if not str(payload.get(key, "")).strip()]
    checks = [{"field": label, "provided": bool(str(payload.get(key, "")).strip()), "status": "missing" if label in missing else "complete"} for key, label in required.items()]
    # Do not store or transmit this demo payload beyond this request.
    return jsonify({
        "ready": not missing,
        "status": "Ready for administrative review" if not missing else "More information needed",
        "missing": missing,
        "checks": checks,
        "disclaimer": "Synthetic demo checklist only. This does not confirm coverage, authorization, credentialing, appointment availability, or scheduling readiness.",
    })


@app.post("/api/ask")
def ask():
    if rate_limited(): return jsonify({"error": "Too many requests. Please wait a minute and try again."}), 429
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip()
    if not message:
        return jsonify({"error": "Please enter a question."}), 400
    if "referral" in message.lower() and any(term in message.lower() for term in ("ready", "schedule", "checklist", "required")):
        return jsonify(referral_checklist(message))
    if any(word in message.lower() for word in ("policy", "requirement", "referral", "onboarding", "administrative")):
        try:
            chunks = retrieve_chunks(message, int(os.getenv("RAG_TOP_K", "5")))
            if not chunks: return jsonify({"message": "I could not find enough information in the uploaded documents.", "citations": [], "excerpts": [], "activity": ["Routed to document retrieval", "No indexed policy evidence found"]})
            citations = [{"chunk_id": c["chunk_id"], "document": c["filename"], "page": c["page"]} for c in chunks]
            excerpts = [{"document": c["filename"], "page": c["page"], "content": c["content"]} for c in chunks]
            return jsonify({"message": "Based on the uploaded documents, review the supporting excerpts below. The answer is limited to the retrieved policy evidence.", "citations": citations, "excerpts": excerpts, "activity": ["Routed to document retrieval", f"Retrieved {len(chunks)} policy chunks", "Returned source-linked evidence"]})
        except Exception: return jsonify({"error": "Policy retrieval is unavailable. Start PostgreSQL and ingest a document first."}), 503
    intent = extract_intent(message)
    if intent.clarification: return jsonify({"message": "I need more detail before searching.", "clarification": intent.clarification, "activity": ["Extracted provider-search fields", "Asked a clarification question"]})
    result = answer_for(message)
    return jsonify({
        **result,
        "timestamp": datetime.now().strftime("%I:%M %p"),
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000)
