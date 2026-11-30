from datetime import datetime
import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

def lookup_npi(message: str):
    """Query the free CMS NPPES API using an NPI or a name from the prompt."""
    params = {"version": "2.1", "limit": "5"}
    npi = re.search(r"\b\d{10}\b", message)
    if npi:
        params["number"] = npi.group()
    else:
        words = re.findall(r"[A-Za-z]+", message)
        ignored = {"find", "provider", "look", "lookup", "search", "for", "doctor", "dr", "npi"}
        names = [word for word in words if word.lower() not in ignored]
        if not names:
            return []
        params["first_name"] = names[0]
        if len(names) > 1:
            params["last_name"] = names[-1]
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
    item = results[0]
    basic = item.get("basic", {})
    address = next((a for a in item.get("addresses", []) if a.get("address_purpose") == "LOCATION"), item.get("addresses", [{}])[0])
    taxonomy = next((t.get("desc") for t in item.get("taxonomies", []) if t.get("primary")), "Specialty not listed")
    name = basic.get("name", " ".join(filter(None, [basic.get("first_name"), basic.get("last_name")]))).title()
    location = ", ".join(filter(None, [address.get("city"), address.get("state")]))
    return {"message": f"Found {name} (NPI {item.get('number')}). Specialty: {taxonomy}. Practice location: {location or 'not listed'}.", "activity": ["Parsed the provider search", "Queried the CMS NPI Registry", "Read the public provider record", "Prepared a source-linked answer"], "source": f"https://npiregistry.cms.hhs.gov/registry/provider-view/{item.get('number')}"}


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/ask")
def ask():
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip()
    if not message:
        return jsonify({"error": "Please enter a question."}), 400
    result = answer_for(message)
    return jsonify({
        **result,
        "timestamp": datetime.now().strftime("%I:%M %p"),
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000)
