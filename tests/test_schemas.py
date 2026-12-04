import asyncio
import json

import pytest
from pydantic import ValidationError

from backend import inci_lookup
from backend.main import app
from backend.schemas import Ingredient, SummaryRequest

SMILES = {
    "cetearyl alcohol": "CCCCCCCCCCCCCCCCCCO.CCCCCCCCCCCCCCCCO",
    "sodium lauryl sulfate": "CCCCCCCCCCCCOS(=O)(=O)[O-].[Na+]",
}


# fake lookup, so no test here touches the cache or PubChem
@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(inci_lookup, "inci_to_smiles", lambda name: SMILES.get(name.lower()))
    monkeypatch.setattr(inci_lookup, "cas_to_smiles", lambda cas: None)


# Send one request straight to the FastAPI app, with no server and no httpx.
# raw_body lets a test send text that is not valid strict JSON (NaN, Infinity).
# Returns (status code, parsed JSON body or text, response headers).
def call(method, path="/summary", body=None, raw_body=None, headers=()):
    raw = raw_body.encode() if raw_body is not None else (json.dumps(body).encode() if body is not None else b"")
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": method, "scheme": "http", "path": path, "raw_path": path.encode(),
        "query_string": b"", "root_path": "", "server": ("test", 80), "client": ("test", 1),
        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(raw)).encode())]
                   + [(k.encode(), v.encode()) for k, v in headers],
    }
    incoming = [{"type": "http.request", "body": raw, "more_body": False}]
    sent = []

    async def receive():
        return incoming.pop(0) if incoming else {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    start = next(m for m in sent if m["type"] == "http.response.start")
    text = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body").decode()
    response_headers = {k.decode(): v.decode() for k, v in start["headers"]}
    try:
        return start["status"], json.loads(text), response_headers
    except json.JSONDecodeError:
        return start["status"], text, response_headers


def post(*ingredients):
    status, body, _ = call("POST", body={"ingredients": list(ingredients)})
    return status, body


def messages(body):
    return " ".join(error["msg"] for error in body["detail"])


# --- endpoint: valid requests ---

def test_valid_single_ingredient():
    status, body = post({"type": "inci", "value": "  Cetearyl Alcohol "})
    assert status == 200
    assert body["blended_hlb"] == 1.4
    assert body["ingredients"][0]["value"] == "Cetearyl Alcohol"
    assert body["ingredients"][0]["blend"] == 100


def test_valid_two_ingredient_blend():
    status, body = post(
        {"type": "inci", "value": "Cetearyl Alcohol", "blend": 70},
        {"type": "inci", "value": "sodium lauryl sulfate", "blend": 30},
    )
    assert status == 200
    assert body["blended_hlb"] == 12.6
    assert body["missing"] == [] and body["missing_blend"] == []


def test_two_ingredients_one_blend_is_not_an_error():
    status, body = post(
        {"type": "inci", "value": "Cetearyl Alcohol", "blend": 70},
        {"type": "inci", "value": "sodium lauryl sulfate"},
    )
    assert status == 200
    assert body["blended_hlb"] is None
    assert body["missing_blend"] == ["sodium lauryl sulfate"]


def test_blends_need_not_sum_to_100():
    status, body = post(
        {"type": "inci", "value": "Cetearyl Alcohol", "blend": 7},
        {"type": "inci", "value": "sodium lauryl sulfate", "blend": 3},
    )
    assert status == 200
    assert body["blended_hlb"] == 12.6


def test_get_summary_is_gone():
    status, _, _ = call("GET")
    assert status == 405


# --- endpoint: CORS ---

def test_preflight_from_the_frontend_is_allowed():
    status, _, headers = call("OPTIONS", headers=[
        ("origin", "http://localhost:5173"),
        ("access-control-request-method", "POST"),
        ("access-control-request-headers", "content-type"),
    ])
    assert status == 200
    assert headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "POST" in headers["access-control-allow-methods"]
    assert "Content-Type" in headers["access-control-allow-headers"]


def test_preflight_from_another_origin_is_refused():
    status, _, headers = call("OPTIONS", headers=[
        ("origin", "http://127.0.0.1:5173"),
        ("access-control-request-method", "POST"),
    ])
    assert status == 400
    assert "access-control-allow-origin" not in headers


# --- endpoint: every validation rule returns 422 ---

@pytest.mark.parametrize("ingredients", [[], [{"type": "inci", "value": f"name {n}"} for n in range(21)]])
def test_ingredient_count_must_be_1_to_20(ingredients):
    status, _ = post(*ingredients)
    assert status == 422


def test_type_must_be_inci_or_cas():
    status, body = post({"type": "smiles", "value": "CCO"})
    assert status == 422
    assert body["detail"][0]["loc"] == ["body", "ingredients", 0, "type"]


@pytest.mark.parametrize("value", ["", "   ", "x" * 201])
def test_value_length(value):
    status, _ = post({"type": "inci", "value": value})
    assert status == 422


def test_value_of_200_characters_is_allowed():
    status, _ = post({"type": "inci", "value": "x" * 200})
    assert status == 200


@pytest.mark.parametrize("blend", [0, -5, 1_000_001, "70", True])
def test_bad_blend(blend):
    status, body = post({"type": "inci", "value": "Cetearyl Alcohol", "blend": blend})
    assert status == 422
    assert body["detail"][0]["loc"] == ["body", "ingredients", 0, "blend"]


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity"])
def test_nan_and_infinity_blend_are_rejected(number):
    raw = '{"ingredients": [{"type": "inci", "value": "Cetearyl Alcohol", "blend": %s}]}' % number
    status, body, _ = call("POST", raw_body=raw)
    assert status == 422
    assert body["detail"][0]["loc"] == ["body", "ingredients", 0, "blend"]


def test_blend_of_one_million_is_allowed():
    status, _ = post({"type": "inci", "value": "Cetearyl Alcohol", "blend": 1_000_000})
    assert status == 200


@pytest.mark.parametrize("value", [
    "Cetearyl Alcohol (and) Ceteareth-20",
    "Cetearyl Alcohol (AND)  Ceteareth-20",
    "Cetearyl Alcohol(and)Ceteareth-20",
])
def test_inci_with_and_is_rejected(value):
    status, body = post({"type": "inci", "value": value})
    assert status == 422
    assert "Ingredient 1" in messages(body)
    assert "Enter each component as its own ingredient" in messages(body)


def test_cas_check_digit_message_names_the_ingredient():
    status, body = post(
        {"type": "inci", "value": "Cetearyl Alcohol", "blend": 50},
        {"type": "cas", "value": "64-17-6", "blend": 50},
    )
    assert status == 422
    assert "Ingredient 2 ('64-17-6')" in messages(body)
    assert "check digit is wrong" in messages(body)


def test_cas_format_message_names_the_ingredient():
    status, body = post({"type": "cas", "value": "64-17-5 (generic)"})
    assert status == 422
    assert "Ingredient 1 ('64-17-5 (generic)')" in messages(body)
    assert "format is wrong" in messages(body)


def test_duplicate_inci_names_both_ingredients():
    status, body = post(
        {"type": "inci", "value": "Cetearyl Alcohol", "blend": 50},
        {"type": "inci", "value": "sodium lauryl sulfate", "blend": 20},
        {"type": "inci", "value": "CETEARYL  alcohol", "blend": 30},
    )
    assert status == 422
    assert "Ingredients 1 and 3 are the same" in messages(body)


def test_duplicate_cas_names_both_ingredients():
    status, body = post({"type": "cas", "value": "64-17-5"}, {"type": "cas", "value": " 64-17-5 "})
    assert status == 422
    assert "Ingredients 1 and 2 are the same" in messages(body)


def test_same_text_as_inci_and_cas_is_not_a_duplicate():
    # different types are never duplicates; this CAS is valid, so the request is accepted
    status, _ = post({"type": "inci", "value": "64-17-5", "blend": 1}, {"type": "cas", "value": "64-17-5", "blend": 1})
    assert status == 200


# --- the models on their own ---

def test_models_clean_the_values():
    request = SummaryRequest(ingredients=[
        {"type": "inci", "value": "  Cetearyl\xa0\xa0Alcohol "},
        {"type": "cas", "value": " 64-17-5 "},
    ])
    assert [i.value for i in request.ingredients] == ["Cetearyl Alcohol", "64-17-5"]


def test_model_rejects_nan_directly():
    with pytest.raises(ValidationError):
        Ingredient(type="inci", value="x", blend=float("nan"))
    with pytest.raises(ValidationError):
        Ingredient(type="inci", value="x", blend=float("inf"))
