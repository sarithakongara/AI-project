from unittest.mock import patch
from app import app, extract_intent, SPECIALTY_ALIASES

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

def test_returns_multiple_mocked_results():
    mock = [{"number":"1234567890","basic":{"first_name":"Ava","last_name":"Lee"},"taxonomies":[{"desc":"Cardiology","primary":True}],"addresses":[{"address_purpose":"LOCATION","city":"Jacksonville","state":"FL"}]},{"number":"1234567891","basic":{"first_name":"Noah","last_name":"Jones"},"taxonomies":[{"desc":"Cardiology","primary":True}],"addresses":[{"address_purpose":"LOCATION","city":"Jacksonville","state":"FL"}]}]
    with patch("app.lookup_npi", return_value=mock):
        body = app.test_client().post("/api/ask", json={"message":"Find cardiologists in Jacksonville, Florida"}).get_json()
    assert len(body["providers"]) == 2
