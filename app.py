from datetime import datetime
import json
import re
import os
from dataclasses import dataclass, asdict
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "careops-local-development-key")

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


@app.post("/api/ask")
def ask():
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip()
    if not message:
        return jsonify({"error": "Please enter a question."}), 400
    intent = extract_intent(message)
    if intent.clarification: return jsonify({"message": "I need more detail before searching.", "clarification": intent.clarification, "activity": ["Extracted provider-search fields", "Asked a clarification question"]})
    result = answer_for(message)
    return jsonify({
        **result,
        "timestamp": datetime.now().strftime("%I:%M %p"),
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000)
