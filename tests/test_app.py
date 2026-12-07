from unittest.mock import patch
from app import app, extract_intent, SPECIALTY_ALIASES, lookup_npi, referral_checklist

def test_extracts_location_and_specialty():
    intent = extract_intent("Find cardiologists in Jacksonville, Florida")
    assert intent.city == "Jacksonville"
    assert intent.state == "FL"
    assert intent.specialty == "cardiologist"

def test_clarifies_ambiguous_request():
    response = app.test_client().post("/api/ask", json={"message": "Find a provider"})
    assert response.status_code == 200
    assert "clarification" in response.get_json()

def test_maps_friendly_specialty_to_cms_taxonomy():
    assert SPECIALTY_ALIASES[extract_intent("Find cardiologists in Jacksonville, Florida").specialty] == "Cardiovascular Disease"

def test_location_specialty_search_does_not_become_provider_name(monkeypatch):
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return b'{"results": []}'
    captured = {}
    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        return FakeResponse()
    monkeypatch.setattr("app.urlopen", fake_urlopen)
    lookup_npi("Find cardiologists in Jacksonville, Florida")
    assert "first_name" not in captured["url"]
    assert "taxonomy_description=Cardiovascular+Disease" in captured["url"]

def test_referral_checklist_reports_missing_fields():
    result = referral_checklist("Is this referral ready to schedule?")
    assert result["ready"] is False
    assert "member_id" in result["missing"]

def test_referral_checklist_accepts_all_demo_fields():
    result = referral_checklist("member ID demo-001, service cardiology, urgency routine, referring provider Dr Demo, destination Jacksonville clinic, authorization auth-001")
    assert result["ready"] is True
    assert result["missing"] == []

def test_returns_multiple_mocked_results():
    mock = [{"number":"1234567890","basic":{"first_name":"Ava","last_name":"Lee"},"taxonomies":[{"desc":"Cardiology","primary":True}],"addresses":[{"address_purpose":"LOCATION","city":"Jacksonville","state":"FL"}]},{"number":"1234567891","basic":{"first_name":"Noah","last_name":"Jones"},"taxonomies":[{"desc":"Cardiology","primary":True}],"addresses":[{"address_purpose":"LOCATION","city":"Jacksonville","state":"FL"}]}]
    with patch("app.lookup_npi", return_value=mock):
        body = app.test_client().post("/api/ask", json={"message":"Find cardiologists in Jacksonville, Florida"}).get_json()
    assert len(body["providers"]) == 2

def test_referral_checklist_reports_missing_fields():
    response = app.test_client().post("/api/referrals/check", json={"service_type": "Cardiology"})
    body = response.get_json()
    assert response.status_code == 200
    assert body["ready"] is False
    assert "Urgency" in body["missing"]

def test_referral_checklist_is_ready_when_all_demo_fields_exist():
    payload = {"member_reference": "DEMO-001", "service_type": "Cardiology", "urgency": "Routine", "ordering_provider": "Dr. Demo", "preferred_location": "Jacksonville"}
    body = app.test_client().post("/api/referrals/check", json=payload).get_json()
    assert body["ready"] is True
