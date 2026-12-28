"""Documents read by AI: templates, the queue, checking, and changing the AI."""
import datetime
import io

import pytest
from PIL import Image

from app import auth, models
from app.database import SessionLocal
from app.services import document_reading, document_readers
from app.services.document_readers import DocumentReader, FoundValue, ReaderError, ReadResult
from app.services.document_templates import DEFAULTS, default_rows, template_for_name

from .conftest import PASSWORD, PDF, PNG, _login, upload
from .test_phase1 import make_lead, request_docs

DEFAULT = {t.key: t for t in DEFAULTS}


@pytest.fixture
def admin():
    db = SessionLocal()
    db.add(models.User(id=3, email="admin@example.com", name="Ada Admin", first_name="Ada", last_name="Admin",
                       role="admin", hashed_password=auth.hash_password(PASSWORD), auth_provider="local"))
    db.commit()
    db.close()
    with _login("admin@example.com") as client:
        yield client


@pytest.fixture
def reading_on(admin):
    assert admin.put("/document-ai", json={"active": "test"}).status_code == 200


class FakeAi(DocumentReader):
    """Stands in for a second AI; each test says what it answers."""
    key, name, description = "fake", "Fake AI", "For tests"

    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def read(self, files, template):
        self.calls.append([f.id for f in files])
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.fixture
def use_ai(monkeypatch, admin):
    def choose(answer):
        ai = FakeAi(answer)
        monkeypatch.setitem(document_readers.READERS, "fake", ai)
        monkeypatch.setattr(document_readers.settings, "document_readers_approved", ["test", "fake"])
        assert admin.put("/document-ai", json={"active": "fake"}).status_code == 200
        return ai
    return choose


def send(staff, anonymous, name="Driver's license", files=(("front.png", PNG),)):
    """A lead uploads a document. Returns the lead and how to see the document again."""
    lead = make_lead(staff)
    _, token = request_docs(staff, lead, items=(name,))
    item = anonymous.get(f"/public/file-requests/{token}").json()["items"][0]

    def add(file_name, data):
        assert upload(anonymous, f"/public/file-requests/{token}/items/{item['id']}/files", file_name, data).status_code == 201

    def see():
        return staff.get(f"/conversations/{lead['conversation_id']}/file-requests").json()[0]

    for file_name, data in files:
        add(file_name, data)
    return see, add


def read_all():
    count = 0
    while document_reading.read_next() is not None:
        count += 1
    return count


def opened(staff, see):
    return staff.get(f"/document-readings/{see()['items'][0]['reading']['id']}").json()


# ---------------------------------------------------------------- templates

def test_templates_are_found_by_the_names_staff_use():
    db = SessionLocal()
    find = lambda name: template_for_name(db, name)  # noqa: E731
    assert find("Driver's license") == find("drivers LICENSE ") == "drivers_license"
    assert find("Driver’s license") == "drivers_license"
    assert find("Health insurance card (front and back)") == "health_insurance_card"
    # Could be a car or a health card, so staff say which.
    assert find("Insurance card") is None
    # On the list, but nothing for AI to find in it.
    assert find("Photos of injuries") == "injury_photos"
    db.close()


def test_every_template_is_complete():
    for t in DEFAULTS:
        keys = [f.key for f in t.fields]
        assert len(keys) == len(set(keys)) and all(f.label and f.example for f in t.fields)


def test_the_migration_starts_with_the_same_list():
    import importlib.util
    spec = importlib.util.spec_from_file_location("m", "alembic/versions/f7a8b9c0d1e2_document_types.py")
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    assert [dict(r, position=i) for i, r in enumerate(migration.STARTING_LIST)] == default_rows()


# ---------------------------------------------------------------- choosing the AI

def test_nothing_is_read_until_an_admin_chooses(staff, anonymous):
    see, _ = send(staff, anonymous)
    assert read_all() == 0
    item = see()["items"][0]
    assert item["template_key"] == "drivers_license" and item["reading"] is None
    assert staff.post(f"/file-request-items/{item['id']}/read", json={}).status_code == 409


def test_only_admins_choose_and_only_approved_ai(staff, admin, client_user):
    assert staff.get("/document-ai").status_code == 403
    assert staff.put("/document-ai", json={"active": "test"}).status_code == 403
    assert client_user.get("/document-templates").status_code == 403
    assert admin.put("/document-ai", json={"active": "some-other-ai"}).status_code == 400
    on = admin.put("/document-ai", json={"active": "test"}).json()
    assert on["active"] == "test" and on["changed_by"] == "Ada Admin"
    assert staff.get("/document-templates").json()["reading_on"] is True
    assert admin.put("/document-ai", json={"active": None}).json()["active"] is None
    assert staff.get("/document-templates").json()["reading_on"] is False


def test_ai_taken_off_the_approved_list_stops_at_once(staff, anonymous, reading_on, monkeypatch):
    see, _ = send(staff, anonymous)
    monkeypatch.setattr(document_readers.settings, "document_readers_approved", [])
    read_all()
    assert see()["items"][0]["reading"]["status"] == "failed"
    assert staff.get("/document-templates").json()["reading_on"] is False


def test_the_ai_can_be_changed(staff, anonymous, reading_on, use_ai):
    see, _ = send(staff, anonymous)
    read_all()
    assert see()["items"][0]["reading"]["reader_name"] == "Test reader"
    use_ai(ReadResult(model="fake-1", fields={"first_name": FoundValue("Dana")}))
    item = see()["items"][0]
    assert staff.post(f"/file-request-items/{item['id']}/read", json={}).status_code == 201
    read_all()
    again = opened(staff, see)
    assert again["reader_name"] == "Fake AI" and again["model"] == "fake-1" and not again["made_up"]
    assert [f["label"] for f in again["fields"]] == [f.label for f in DEFAULT["drivers_license"].fields]


# ---------------------------------------------------------------- reading and checking

def test_upload_read_check_confirm(staff, anonymous, reading_on):
    see, _ = send(staff, anonymous)
    assert see()["items"][0]["reading"]["status"] == "queued"
    assert read_all() == 1
    reading = opened(staff, see)
    assert reading["status"] == "ready" and reading["made_up"] and reading["is_latest"]
    fields = {f["key"]: f for f in reading["fields"]}
    assert fields["last_name"]["value"] == "Sample" and fields["last_name"]["page"] == 1
    assert fields["last_name"]["warnings"] == ["The lead says Ng."]
    assert fields["license_number"]["unclear"] and fields["expiration_date"]["value"] is None

    done = staff.post(f"/document-readings/{reading['id']}/confirm",
                      json={"values": {"last_name": " Ng ", "expiration_date": "2031-04-12", "not_a_field": "x"}}).json()
    fields = {f["key"]: f for f in done["fields"]}
    assert done["status"] == "confirmed" and done["confirmed_by"] == "Alice Intake"
    assert fields["last_name"]["value"] == "Ng" and fields["last_name"]["ai_value"] == "Sample"
    assert fields["last_name"]["warnings"] == []
    assert fields["expiration_date"]["value"] == "04/12/2031" and "not_a_field" not in fields
    assert [e["kind"] for e in see()["events"]] == ["sent", "opened", "uploaded", "completed", "read", "confirmed"]


def test_the_lead_itself_is_never_changed(staff, anonymous, reading_on):
    see, _ = send(staff, anonymous)
    read_all()
    staff.post(f"/document-readings/{opened(staff, see)['id']}/confirm", json={"values": {"last_name": "Other"}})
    db = SessionLocal()
    assert db.query(models.Lead).one().last_name == "Ng"
    db.close()


def test_front_and_back_are_read_together(staff, anonymous, use_ai, monkeypatch):
    monkeypatch.setattr(document_reading.settings, "document_reading_delay_seconds", 60)
    ai = use_ai(ReadResult(model="fake-1"))
    see, _ = send(staff, anonymous, files=(("front.png", PNG), ("back.png", PNG)))
    assert read_all() == 0  # still waiting for more
    db = SessionLocal()
    db.query(models.DocumentReading).one().run_after = datetime.datetime(2026, 1, 1)
    db.commit()
    db.close()
    assert read_all() == 1 and len(ai.calls[0]) == 2


def test_a_later_file_means_a_new_reading(staff, anonymous, reading_on):
    see, add = send(staff, anonymous)
    read_all()
    first = opened(staff, see)
    add("back.png", PNG)
    read_all()
    assert len(opened(staff, see)["files"]) == 2
    late = staff.post(f"/document-readings/{first['id']}/confirm", json={"values": {}})
    assert late.status_code == 409


def test_staff_say_what_an_unknown_document_is(staff, anonymous, reading_on):
    see, _ = send(staff, anonymous, name="Insurance card")
    assert read_all() == 0
    item = see()["items"][0]
    assert staff.post(f"/file-request-items/{item['id']}/read", json={}).status_code == 400
    assert staff.post(f"/file-request-items/{item['id']}/read", json={"template_key": "car_insurance_card"}).status_code == 201
    read_all()
    assert opened(staff, see)["template_name"] == "Car insurance card"


def test_wrong_document_is_flagged(staff, anonymous, use_ai):
    use_ai(ReadResult(model="fake-1", matches=False, readable=False, note="This looks like a receipt."))
    see, _ = send(staff, anonymous)
    read_all()
    reading = opened(staff, see)
    assert reading["status"] == "ready" and reading["matches"] is False and reading["note"] == "This looks like a receipt."


def test_only_what_the_template_asks_for_is_kept(staff, anonymous, use_ai):
    use_ai(ReadResult(model="fake-1", fields={
        "first_name": FoundValue("  Dana  ", file_id=999, page=-1), "social_security_number": FoundValue("000-00-0000")}))
    see, _ = send(staff, anonymous)
    read_all()
    reading = opened(staff, see)
    first = reading["fields"][0]
    assert "000-00-0000" not in str(reading)
    assert first["value"] == "Dana" and first["file_id"] is None and first["page"] is None


# ---------------------------------------------------------------- when things go wrong

def test_ai_outage_never_costs_the_upload(staff, anonymous, use_ai):
    use_ai(ReaderError("The AI didn't answer.", retry=True))
    see, _ = send(staff, anonymous)
    for _ in range(document_reading.MAX_ATTEMPTS):
        assert read_all() == 1
        db = SessionLocal()
        db.query(models.DocumentReading).update({models.DocumentReading.run_after: datetime.datetime(2026, 1, 1)})
        db.commit()
        db.close()
    assert read_all() == 0  # gives up instead of trying for ever
    item = see()["items"][0]
    assert item["received_at"] and item["files"]
    assert item["reading"]["status"] == "failed" and item["reading"]["error"] == "The AI didn't answer."


def test_document_contents_never_reach_the_log(staff, anonymous, use_ai, caplog):
    use_ai(ValueError("could not parse 'Dana Ng 04/12/1988'"))
    see, _ = send(staff, anonymous)
    read_all()
    assert "ValueError" in caplog.text and "1988" not in caplog.text
    assert "1988" not in str(see())


def test_a_reading_cut_off_by_a_restart_is_picked_up_again(staff, anonymous, reading_on):
    see, _ = send(staff, anonymous)
    db = SessionLocal()
    reading = db.query(models.DocumentReading).one()
    reading.status, reading.started_at, reading.attempts = "reading", datetime.datetime(2026, 1, 1), 1
    db.commit()
    db.close()
    assert read_all() == 1 and see()["items"][0]["reading"]["status"] == "ready"


# ---------------------------------------------------------------- checks on values

def test_value_checks():
    license_, car = DEFAULT["drivers_license"], DEFAULT["car_insurance_card"]
    check = document_reading.warnings_for
    assert check(license_, "expiration_date", "04/12/2020", None) == ["This date has passed."]
    assert check(license_, "date_of_birth", "unknown", None) == ["This isn't a date. Use MM/DD/YYYY."]
    assert check(license_, "date_of_birth", "04/12/88", None) == ["Write the year with four digits."]
    assert check(car, "vin", "1M8GDM9AXKP042788", None) == []
    assert "add up" in check(car, "vin", "1M8GDM9AXKP042789", None)[0]
    assert "17 characters" in check(car, "vin", "1M8GDM9AX", None)[0]
    lead = models.Lead(first_name="Dana", last_name="Ng")
    assert check(car, "insured_name", "NG, DANA", lead) == []
    assert check(car, "insured_name", "John Ng", lead) == ["The lead says Dana Ng."]


# ---------------------------------------------------------------- the file on screen

def test_iphone_photos_can_be_seen(staff, anonymous, client_user):
    photo = io.BytesIO()
    Image.new("RGB", (64, 48), "navy").save(photo, "HEIF")
    see, _ = send(staff, anonymous, files=(("IMG_1.heic", photo.getvalue()), ("report.pdf", PDF)))
    heic, pdf = (f["id"] for f in see()["items"][0]["files"])
    shown = staff.get(f"/request-files/{heic}/preview")
    assert shown.headers["content-type"] == "image/jpeg" and Image.open(io.BytesIO(shown.content)).size == (64, 48)
    assert staff.get(f"/request-files/{pdf}/preview").content.startswith(b"%PDF")
    staff.get(f"/request-files/{pdf}/preview")
    assert [e["kind"] for e in see()["events"]].count("viewed") == 2  # once per file, not per look
    assert client_user.get(f"/request-files/{pdf}/preview").status_code == 403
    assert anonymous.get(f"/request-files/{pdf}/preview").status_code == 401


def test_a_damaged_photo_says_so(staff, anonymous):
    see, _ = send(staff, anonymous, files=(("scan.tif", b"II*\x00" + b"\x00" * 500),))
    assert staff.get(f"/request-files/{see()['items'][0]['files'][0]['id']}/preview").status_code == 415


# ---------------------------------------------------------------- the list of documents (admins)

MEDICAL_RECORDS = {
    "name": "Medical records",
    "description": "Records from a doctor or hospital visit.",
    "also_called": ["doctor's records", "hospital records"],
    "fields": [
        {"label": "Provider", "hint": "The doctor or hospital"},
        {"label": "Date of visit", "type": "date"},
        {"label": "Diagnosis", "type": "long_text"},
    ],
}


def names(client):
    return [t["name"] for t in client.get("/document-templates").json()["templates"]]


def test_the_request_choices_are_the_list(staff):
    listed = staff.get("/document-templates").json()["templates"]
    assert [t["name"] for t in listed] == [t.name for t in DEFAULTS]
    assert {t["name"]: t["reads"] for t in listed}["Photos of injuries"] is False
    assert {t["name"]: t["reads"] for t in listed}["Police report"] is True


def test_only_admins_change_the_list(staff, client_user):
    assert staff.get("/document-types").status_code == 403
    assert staff.post("/document-types", json=MEDICAL_RECORDS).status_code == 403
    assert staff.delete("/document-types/police_report").status_code == 403
    assert client_user.get("/document-templates").status_code == 403


def test_a_new_document_is_asked_for_and_read(staff, anonymous, admin, reading_on):
    res = admin.post("/document-types", json=MEDICAL_RECORDS)
    assert res.status_code == 201, res.text
    made = res.json()
    assert made["key"] == "medical_records" and [f["key"] for f in made["fields"]] == ["provider", "date_of_visit", "diagnosis"]
    assert names(staff)[-1] == "Medical records"

    see, _ = send(staff, anonymous, name="Hospital records")  # another name for it
    assert see()["items"][0]["template_key"] == "medical_records"
    assert read_all() == 1
    reading = opened(staff, see)
    assert reading["template_name"] == "Medical records"
    assert [f["label"] for f in reading["fields"]] == ["Provider", "Date of visit", "Diagnosis"]
    assert reading["fields"][0]["value"] == "Sample provider"


def test_changing_a_document_keeps_its_field_keys(admin):
    made = admin.post("/document-types", json=MEDICAL_RECORDS).json()
    fields = made["fields"]
    fields[0]["label"] = "Doctor or hospital"
    changed = admin.put("/document-types/medical_records", json={
        **MEDICAL_RECORDS, "name": "Medical records and notes",
        "fields": [fields[2], fields[0], {"label": "Treatment"}]}).json()
    assert changed["key"] == "medical_records"
    assert [(f["key"], f["label"]) for f in changed["fields"]] == [
        ("diagnosis", "Diagnosis"), ("provider", "Doctor or hospital"), ("treatment", "Treatment")]


def test_a_name_points_to_one_document(admin):
    res = admin.post("/document-types", json={**MEDICAL_RECORDS, "also_called": ["Police report"]})
    assert res.status_code == 409 and "Police report" in res.json()["detail"]
    assert admin.post("/document-types", json={"name": "  "}).status_code == 400
    two = {"name": "Bills", "fields": [{"label": "Total"}, {"label": "total"}]}
    assert admin.post("/document-types", json=two).status_code == 400
    assert admin.post("/document-types", json={"name": "Bills", "fields": [{"label": "Total", "type": "money"}]}).status_code == 400


def test_a_removed_document_keeps_its_readings(staff, anonymous, admin, reading_on):
    see, _ = send(staff, anonymous, name="Police report")
    read_all()
    assert admin.delete("/document-types/police_report").status_code == 204
    assert "Police report" not in names(staff)
    assert opened(staff, see)["template_name"] == "Police report"
    # Asked for by that name now, it is just a document: nothing is read.
    lead = make_lead(staff, number="48002", phone="(201) 555-0102")
    data, _ = request_docs(staff, lead, items=("Police report",))
    assert data["items"][0]["template_key"] is None
    # The name is free again, under a new key.
    again = admin.post("/document-types", json={"name": "Police report"}).json()
    assert again["key"] == "police_report_2"


def test_fields_added_later_are_read_from_then_on(staff, anonymous, admin, reading_on):
    see, _ = send(staff, anonymous, name="Medical bills")
    assert read_all() == 0
    item = see()["items"][0]
    assert item["template_key"] == "medical_bills"
    assert staff.post(f"/file-request-items/{item['id']}/read", json={}).status_code == 400
    admin.put("/document-types/medical_bills", json={"name": "Medical bills", "fields": [{"label": "Amount due"}]})
    assert staff.post(f"/file-request-items/{item['id']}/read", json={}).status_code == 201
    assert read_all() == 1 and opened(staff, see)["fields"][0]["label"] == "Amount due"


def test_admins_set_the_order(staff, admin):
    keys = [t["key"] for t in admin.get("/document-types").json()]
    assert admin.put("/document-type-order", json={"keys": keys[::-1]}).status_code == 200
    assert names(staff)[0] == "Medical bills"
    assert admin.put("/document-type-order", json={"keys": keys[:2]}).status_code == 409
