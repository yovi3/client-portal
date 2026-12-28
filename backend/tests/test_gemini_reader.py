"""Gemini: the key and model in Admin settings, and reading a document. Google is never
called: a stand-in answers the way the Gemini API does."""
import base64
import json

import pytest

from app import models
from app.database import SessionLocal
from app.services import document_readers
from app.services.document_readers import gemini

from .conftest import PNG
from .test_document_readings import admin, opened, read_all, send  # noqa: F401  (admin is a fixture)

KEY = "AIzaSy-made-up-key-1234"
MODELS = [
    ("gemini-2.5-flash", "Gemini 2.5 Flash", ["generateContent"]),
    ("gemini-2.5-pro", "Gemini 2.5 Pro", ["generateContent"]),
    ("gemini-3-flash-preview", "Gemini 3 Flash Preview", ["generateContent"]),
    ("gemini-2.5-flash-lite", "Gemini 2.5 Flash-Lite", ["generateContent"]),
    ("gemini-embedding-001", "Gemini Embedding", ["embedContent"]),
    ("gemini-2.5-flash-preview-tts", "Gemini 2.5 Flash TTS", ["generateContent"]),
    ("gemini-2.5-flash-image", "Nano Banana", ["generateContent"]),
    ("gemma-3-27b-it", "Gemma 3 27B", ["generateContent"]),
]


class Answer:
    def __init__(self, status, body):
        self.status_code, self.ok, self.body = status, 200 <= status < 300, body

    def json(self):
        if isinstance(self.body, str):
            raise ValueError
        return self.body


def reply(fields, matches=True, readable=True, note=None, finish="STOP"):
    text = json.dumps({"matches": matches, "readable": readable, "note": note, "fields": fields})
    return Answer(200, {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": finish}],
                        "modelVersion": "gemini-2.5-flash-001"})


@pytest.fixture
def google(monkeypatch):
    """Stands in for the Gemini API. Set .read to what generateContent answers."""
    class Google:
        calls = []
        key_ok = True
        read = reply([])

        def request(self, method, url, headers=None, timeout=None, params=None, json=None):
            self.calls.append({"method": method, "url": url, "headers": headers, "body": json})
            if headers.get("x-goog-api-key") != KEY or not self.key_ok:
                return Answer(400, {"error": {"code": 400, "status": "INVALID_ARGUMENT",
                                              "details": [{"reason": "API_KEY_INVALID"}]}})
            if url.endswith("/models"):
                return Answer(200, {"models": [{"name": f"models/{i}", "displayName": n, "supportedGenerationMethods": m}
                                               for i, n, m in MODELS]})
            return self.read

    fake = Google()
    monkeypatch.setattr(gemini.requests, "request", fake.request)
    monkeypatch.setattr(document_readers.settings, "document_readers_approved", ["test", "gemini"])
    return fake


def gemini_of(admin):  # noqa: F811
    return next(r for r in admin.get("/document-ai").json()["readers"] if r["key"] == "gemini")


@pytest.fixture
def gemini_on(admin, google):  # noqa: F811
    assert admin.put("/document-ai/readers/gemini", json={"api_key": KEY}).status_code == 200
    assert admin.put("/document-ai", json={"active": "gemini"}).status_code == 200
    return google


def test_only_approved_on_the_server(admin):  # noqa: F811
    assert all(r["key"] != "gemini" for r in admin.get("/document-ai").json()["readers"])
    assert admin.put("/document-ai/readers/gemini", json={"api_key": KEY}).status_code == 404


def test_the_key_is_tried_kept_secret_and_a_model_chosen(admin, staff, google):  # noqa: F811
    before = gemini_of(admin)
    assert before["needs_key"] and before["missing_setup"] == "Enter a Gemini API key." and before["key_hint"] is None
    assert admin.put("/document-ai", json={"active": "gemini"}).status_code == 409
    assert staff.put("/document-ai/readers/gemini", json={"api_key": KEY}).status_code == 403

    res = admin.put("/document-ai/readers/gemini", json={"api_key": f"  {KEY}\n"})
    assert res.status_code == 200 and KEY not in res.text
    after = gemini_of(admin)
    assert after["key_hint"] == "…1234" and after["model"] == "gemini-2.5-flash" and after["missing_setup"] is None
    assert after["key_saved_by"] == "Ada Admin"
    assert google.calls[-1]["headers"]["x-goog-api-key"] == KEY and KEY not in google.calls[-1]["url"]
    db = SessionLocal()
    stored = db.get(models.AppSetting, "reader.gemini.api_key").value
    db.close()
    assert KEY not in stored and "1234" not in stored

    models_list = admin.get("/document-ai/readers/gemini/models").json()
    assert [m["id"] for m in models_list] == ["gemini-2.5-flash", "gemini-3-flash-preview", "gemini-2.5-pro",
                                              "gemini-2.5-flash-lite"]
    assert [m["recommended"] for m in models_list] == [True, False, False, False]

    assert admin.put("/document-ai/readers/gemini", json={"model": "gemini-2.5-pro"}).json()["readers"][1]["model"] == "gemini-2.5-pro"
    assert admin.put("/document-ai/readers/gemini", json={"model": "gemini-2.5-flash-image"}).status_code == 400
    assert gemini_of(admin)["model"] == "gemini-2.5-pro"

    assert admin.put("/document-ai", json={"active": "gemini"}).json()["active"] == "gemini"
    off = admin.delete("/document-ai/readers/gemini/key").json()
    assert off["active"] is None  # no key, no reading
    assert gemini_of(admin)["key_hint"] is None


def test_a_refused_key_is_not_saved(admin, google):  # noqa: F811
    res = admin.put("/document-ai/readers/gemini", json={"api_key": "AIzaSy-wrong"})
    assert res.status_code == 400 and "refused" in res.json()["detail"]
    assert gemini_of(admin)["key_hint"] is None


def test_gemini_reads_a_document(staff, anonymous, gemini_on, caplog):
    gemini_on.read = reply([
        {"key": "first_name", "value": "Dana", "file": 1, "page": 1, "quote": "DANA", "unclear": False},
        {"key": "last_name", "value": "Ng", "file": 1, "page": 1, "quote": "NG", "unclear": True},
        {"key": "date_of_birth", "value": None, "unclear": False},
        {"key": "favourite_colour", "value": "blue", "file": 1, "unclear": False},
        {"key": "first_name", "value": "Second answer", "file": 1, "unclear": False},
    ], note="Only the front was sent.")
    see, _ = send(staff, anonymous)
    assert read_all() == 1

    call = gemini_on.calls[-1]
    assert call["method"] == "POST" and call["url"].endswith("/models/gemini-2.5-flash:generateContent")
    picture = next(p["inlineData"] for p in call["body"]["contents"][0]["parts"] if "inlineData" in p)
    assert picture["mimeType"] == "image/png" and base64.b64decode(picture["data"]) == PNG
    asked = call["body"]["generationConfig"]["responseSchema"]["properties"]["fields"]["items"]["properties"]["key"]["enum"]
    assert asked[:3] == ["first_name", "last_name", "date_of_birth"]

    reading = opened(staff, see)
    file_id = see()["items"][0]["files"][0]["id"]
    by_key = {f["key"]: f for f in reading["fields"]}
    assert by_key["first_name"]["value"] == "Dana" and by_key["first_name"]["file_id"] == file_id
    assert by_key["last_name"]["unclear"] is True
    assert by_key["date_of_birth"]["value"] is None
    assert "favourite_colour" not in by_key
    assert reading["reader_name"] == "Gemini (Google)" and reading["model"] == "gemini-2.5-flash-001"
    assert reading["note"] == "Only the front was sent."
    assert KEY not in caplog.text and "Dana" not in caplog.text


@pytest.mark.parametrize("answer, status, error", [
    (Answer(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED"}}), "queued", None),
    (Answer(503, "Service Unavailable"), "queued", None),
    (Answer(200, {"candidates": [{"content": {"parts": [{"text": "not json"}]}, "finishReason": "STOP"}]}), "queued", None),
    (Answer(404, {"error": {"code": 404, "status": "NOT_FOUND"}}), "failed", "isn't available any more"),
    (Answer(200, {"promptFeedback": {"blockReason": "OTHER"}}), "failed", "wouldn't read"),
    (reply([], finish="SAFETY"), "failed", "wouldn't read"),
])
def test_when_gemini_doesnt_read_it(staff, anonymous, gemini_on, answer, status, error):
    gemini_on.read = answer
    see, _ = send(staff, anonymous)
    assert read_all() == 1
    reading = see()["items"][0]["reading"]
    assert reading["status"] == status
    assert (error is None and reading["error"] is None) or error in reading["error"]


def test_a_key_google_stops_accepting_fails_the_reading(staff, anonymous, gemini_on):
    gemini_on.key_ok = False
    see, _ = send(staff, anonymous)
    read_all()
    reading = see()["items"][0]["reading"]
    assert reading["status"] == "failed" and "Admin settings" in reading["error"]
