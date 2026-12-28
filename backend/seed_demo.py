"""Sample data for local testing, added on top of seed.py.

Run:  .venv/bin/python seed.py && .venv/bin/python seed_demo.py
All names, phone numbers (+1 555-01xx, reserved for fiction) and emails are made up.
"""
import datetime as dt
import hashlib
import os
import random
import secrets
import uuid

from app import crud, models, schemas
from app.config import get_settings
settings = get_settings()
from app.database import SessionLocal
from app.services.conversations import get_or_create

random.seed(7)
NOW = dt.datetime.now(dt.timezone.utc)


def ago(days=0, hours=0, minutes=0):
    return NOW - dt.timedelta(days=days, hours=hours, minutes=minutes)


db = SessionLocal()


def user(email, name, role, **profile):
    existing = db.query(models.User).filter_by(email=email).first()
    if existing:
        return existing
    first, _, last = name.partition(" ")
    data = schemas.UserCreate(email=email, name=name, password="password123", role=role,
                              profile_data=profile or None)
    u = crud.create_user(db=db, user_data=data)
    u.first_name, u.last_name = first, last
    db.commit()
    return u


def staff_by_email(email):
    return db.query(models.User).filter_by(email=email).one()


def thread(conv, lines, start, lead=None, case=None):
    """lines: (who, text, status). who = User (staff/client) or None (the contact texting in)."""
    t = start if start.tzinfo else start.replace(tzinfo=dt.timezone.utc)
    last = None
    for who, text, status in lines:
        t = t + dt.timedelta(minutes=random.randint(3, 240))
        inbound = who is None or who.role == "client"
        m = models.Message(
            content=text, timestamp=t, is_read=not inbound or t < ago(hours=6),
            channel="sms", sms_status=status or ("received" if inbound else "delivered"),
            sms_sid=f"SM{uuid.uuid4().hex}", conversation_id=conv.id,
            lead_id=lead.id if lead else None, case_id=case.id if case else None,
            sender_id=who.id if who else None,
        )
        db.add(m)
        last = t
    conv.last_message_at = last
    db.commit()


# ---------------------------------------------------------------- staff
admin = user("admin@example.com", "Dana Whitfield", "admin")
maria = user("maria@example.com", "Maria Lopez", "case manager", bar_number="CM-210")
david = user("david@example.com", "David Chen", "lawyer", bar_number="NY-44120")
sarah = user("sarah@example.com", "Sarah Kim", "other", bar_number="PL-031")
alice = staff_by_email("lawyer1@example.com")
bob = staff_by_email("other@example.com")
for u, login in [(alice, "APRIME"), (maria, "MLOPEZ"), (david, "DCHEN"), (sarah, "SKIM")]:
    u.lawbase_login = login
db.commit()
STAFF = [alice, maria, david, sarah]

# ---------------------------------------------------------------- leads
LEADS = [
    # number, first, last, phone, type, lb_status, reason, assigned, source, days ago, status
    ("4058", "Jennifer", "Alvarez", "+15550100101", "AUTO", "In Progress", "Waiting for police report", maria, "lawbase", 2, "open"),
    ("4061", "Marcus", "Bell", "+15550100102", "W/C", "New", "Intake call scheduled", david, "lawbase", 1, "open"),
    ("4063", "Priya", "Natarajan", "+15550100103", "FALLDOWN", "In Progress", "Collecting photos of the scene", sarah, "lawbase", 4, "open"),
    ("4066", "Tomasz", "Nowak", "+15550100104", "AUTO", "New", "Left voicemail", maria, "lawbase", 0, "open"),
    ("4070", "Grace", "O'Connor", "+15550100105", "MED MAL", "In Progress", "Records requested from hospital", alice, "lawbase", 6, "open"),
    ("4072", "Luis", "Ramirez", "+15550100106", "W/C", "New", None, None, "lawbase", 0, "open"),
    ("4075", "Hannah", "Weiss", "+15550100107", "AUTO", "In Progress", "Insurance info received", david, "lawbase", 3, "open"),
    ("M-12", "Kevin", "Osei", "+15550100108", "FALLDOWN", None, None, sarah, "manual", 5, "open"),
    ("M-13", "Olivia", "Brooks", "+15550100109", "AUTO", None, None, None, "manual", 1, "open"),
    ("4040", "Robert", "Fischer", "+15550100110", "AUTO", "Accepted", "Retainer signed", maria, "lawbase", 14, "signed"),
    ("4031", "Amina", "Haddad", "+15550100111", "W/C", "Rejected", "No liability", david, "lawbase", 20, "closed"),
    ("4022", "Ethan", "Parker", "+15550100112", "FALLDOWN", "Closed", "Client went with another firm", alice, "lawbase", 30, "closed"),
]
leads = {}
for i, (num, first, last, phone, ltype, lbs, reason, who, source, days, status) in enumerate(LEADS):
    lead = db.query(models.Lead).filter_by(lead_number=num).first() or models.Lead(lead_number=num)
    lead.first_name, lead.last_name, lead.phone, lead.lead_type = first, last, phone, ltype
    lead.lb_status, lead.lb_current_status, lead.status, lead.source = lbs, reason, status, source
    lead.assigned_user_id = who.id if who else None
    lead.assigned_login = who.lawbase_login if who else None
    lead.assigned_name = who.name if who else None
    lead.email = f"{first.lower()}.{last.lower().replace(chr(39), '')}@example.com"
    lead.language = "Spanish" if first in ("Luis", "Jennifer") else "English"
    lead.created_at = ago(days=days, hours=random.randint(1, 9))
    if source == "lawbase":
        lead.lawbase_serial = 900000 + int(num)
        lead.security_level = 1
        lead.synced_at = ago(minutes=12)
    lead.created_by_user_id = admin.id if source == "manual" else None
    db.add(lead)
    db.flush()
    leads[num] = lead
db.commit()

LEAD_TEXTS = {
    "4058": [
        (maria, "Hi Jennifer, this is Maria from Davis, Saperstein & Salomon. Thanks for reaching out about your accident. Is now a good time to talk?", None),
        (None, "Hi yes, I can talk after 5pm today", None),
        (maria, "Perfect, I'll call you at 5:15. Do you have the police report number?", None),
        (None, "Its 2026-NYPD-118845", None),
        (maria, "Got it, thank you. I've requested the report. I'll text you as soon as it arrives.", None),
        (None, "Thank you so much. My back still hurts a lot", None),
    ],
    "4061": [
        (david, "Hello Marcus, David Chen here. We received your workers' comp inquiry. Can we schedule an intake call tomorrow at 10am?", None),
        (None, "Tomorrow 10 works", None),
        (david, "Great, talk then. Please have your employer's name and the date of the injury handy.", None),
    ],
    "4063": [
        (sarah, "Hi Priya, Sarah from DSS. Could you send photos of where you fell? You can use the secure link I'm about to send.", None),
        (None, "Sure, I took some at the store that day", None),
        (None, "Also the manager gave me an incident report copy", None),
        (sarah, "That's very helpful. Please upload the incident report too.", None),
    ],
    "4066": [
        (None, "Hello I was told to text this number about a car accident yesterday", None),
    ],
    "4070": [
        (alice, "Ms. O'Connor, we've sent the records request to St. Vincent's. It usually takes 2–3 weeks.", None),
        (None, "Ok. Do you need anything else from me?", None),
        (alice, "A list of all doctors you saw after the surgery would help. No rush.", None),
        (None, "I'll write it up this weekend", None),
        (alice, "Thank you, Grace.", "failed"),
    ],
    "4075": [
        (david, "Hi Hannah, we got your insurance card, thanks. The adjuster will probably call you; please don't give a recorded statement before talking to us.", None),
        (None, "Understood! They already called once and I didn't answer", None),
        (david, "Good. Send me their number and I'll contact them.", None),
        (None, "+1 555 0199 400, claim number 77-310-552", None),
    ],
    "M-12": [
        (sarah, "Hi Kevin, following up on your call. Are you still being treated for the knee injury?", None),
        (None, "Yes physical therapy twice a week", None),
    ],
    "4040": [
        (maria, "Robert, the retainer is signed. Welcome aboard! David will be your attorney.", None),
        (None, "Thanks Maria!", None),
    ],
}
lead_convs = {}
for num, lead in leads.items():
    conv = get_or_create(db, lead.phone, contact_name=lead.name, lead_id=lead.id)
    lead_convs[num] = conv
    if num in LEAD_TEXTS and not conv.messages:
        thread(conv, LEAD_TEXTS[num], lead.created_at, lead=lead)
db.commit()

# ---------------------------------------------------------------- needs assigning (unknown numbers)
UNKNOWN = [
    ("+15550100150", None, ["Hi, my cousin said you handle slip and fall cases. I fell at work last week", "Can someone call me?"]),
    ("+15550100151", "Fatima", ["Hola, necesito ayuda con un accidente de carro. Hablan español?"]),
    ("+15550100152", None, ["Is this the law office? I have a question about my case number LB-1001"]),
    ("+15550100153", None, ["STOP"]),
]
for i, (phone, name, texts) in enumerate(UNKNOWN):
    conv = get_or_create(db, phone, contact_name=name)
    if not conv.messages:
        thread(conv, [(None, t, None) for t in texts], ago(hours=20 - i * 4))
    if texts == ["STOP"]:
        conv.sms_opted_out, conv.sms_opted_out_at = True, conv.last_message_at
db.commit()

# ---------------------------------------------------------------- clients and cases
CLIENTS = [
    ("robert.fischer@example.com", "Robert Fischer", "+15550100110", "Brooklyn", "NY"),
    ("lena.morris@example.com", "Lena Morris", "+15550100120", "Queens", "NY"),
    ("james.okafor@example.com", "James Okafor", "+15550100121", "Newark", "NJ"),
    ("sofia.rossi@example.com", "Sofia Rossi", "+15550100122", "Bronx", "NY"),
]
clients = [user(e, n, "client", phone=p, city=c, state=s, country="USA") for e, n, p, c, s in CLIENTS]

CASES = [
    ("Fischer v. Metro Cab Co.", "Rear-end collision on Atlantic Ave; whiplash and lower back injury.", "LB-2040", "AUTO", "high", [clients[0]], [david, maria]),
    ("Morris – Workers' Compensation", "Warehouse injury, torn rotator cuff. Employer disputes timeline.", "LB-2041", "W/C", "medium", [clients[1]], [alice, sarah]),
    ("Okafor v. ShopRight Stores", "Slip on unmarked wet floor; fractured wrist.", "LB-2042", "FALLDOWN", "medium", [clients[2]], [david, sarah]),
    ("Rossi v. Mercy General Hospital", "Delayed diagnosis after ER visit. Expert review pending.", "LB-2043", "MED MAL", "high", [clients[3]], [alice, maria, bob]),
]
cases = []
for title, desc, lbnum, ctype, prio, cl, staff in CASES:
    case = db.query(models.Case).filter_by(lawbase_case_number=lbnum).first()
    if not case:
        case = crud.create_case(db=db, case=schemas.CaseCreate(
            title=title, description=desc, lawbase_case_number=lbnum,
            client_ids=[c.id for c in cl], personnel_ids=[s.id for s in staff]))
        case.case_type, case.category, case.priority = ctype, ctype, prio
        db.commit()
    cases.append(case)

# Robert's lead signed and became case LB-2040: move his conversation to the case.
lead_convs["4040"].case_id = cases[0].id
db.commit()

CASE_TEXTS = [
    [(clients[1], "Hi, the insurance company sent me a letter asking for a statement. What should I do?", None),
     (sarah, "Hi Lena, please don't respond to them. Send us a photo of the letter and Alice will handle it.", None),
     (clients[1], "Ok I'll send it tonight", None)],
    [(david, "James, your MRI appointment is confirmed for Thursday 9am at Newark Imaging.", None),
     (clients[2], "Thanks, will be there", None),
     (david, "Please bring your ID and the referral letter.", None)],
    [(alice, "Sofia, the expert review came back. Can you come in Monday at 2pm to go over it?", None),
     (clients[3], "Yes, Monday works. Should I bring my husband?", None),
     (alice, "Of course, he's welcome.", None),
     (clients[3], "See you then", None)],
]
for case, lines in zip(cases[1:], CASE_TEXTS):
    phone = case.clients[0].client_profile.phone
    conv = get_or_create(db, phone, contact_name=case.clients[0].name, case_id=case.id)
    if not conv.messages:
        thread(conv, lines, ago(days=3), case=case)
conv = lead_convs["4040"]
thread(conv, [(david, "Robert, I'm your attorney now. We've sent a letter of representation to Metro Cab's insurer.", None),
              (clients[0], "Great. My chiropractor wants to know who to bill", None),
              (david, "I'll email you the letter of protection for them today.", None)], ago(days=1), case=cases[0])

# Portal messages (no texting) on a case
for who, text, h in [(alice, "Uploaded the draft complaint for review.", 30), (maria, "Reviewed, two small edits on page 3.", 26)]:
    db.add(models.Message(content=text, case_id=cases[3].id, sender_id=who.id, channel="portal",
                          timestamp=ago(hours=h), is_read=True))
db.commit()

# ---------------------------------------------------------------- team chat
TEAM = [
    (maria, david, "Can you take the Bell intake call tomorrow at 10? I'm in court."),
    (david, maria, "Yes, I've got it."),
    (maria, david, "Thanks! Notes are on lead 4061."),
    (sarah, alice, "St. Vincent's says the records request needs a new HIPAA form, the old one expired."),
    (alice, sarah, "Ugh. Can you text Grace a new one to sign?"),
    (sarah, alice, "Sending the link now."),
    (admin, maria, "Reminder: team meeting Friday 9:30 in the large conference room."),
    (david, sarah, "Priya uploaded the store incident report. Looks like they admitted the floor was wet."),
]
if not db.query(models.DirectMessage).count():
    for i, (a, b, text) in enumerate(TEAM):
        db.add(models.DirectMessage(sender_id=a.id, receiver_id=b.id, content=text,
                                    timestamp=ago(hours=len(TEAM) * 2 - i * 2), is_read=i < len(TEAM) - 2))
    db.commit()

# ---------------------------------------------------------------- document requests (secure links)
TINY_PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj "
            b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 144]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj "
            b"4 0 obj<</Length 52>>stream\nBT /F1 18 Tf 30 70 Td (SAMPLE DOCUMENT) Tj ET\nendstream endobj "
            b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")


def store(request_id, name):
    folder = os.path.join(settings.upload_directory, "file_requests", str(request_id))
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{uuid.uuid4().hex}.pdf")
    with open(path, "wb") as f:
        f.write(TINY_PDF)
    return models.RequestFile(request_id=request_id, original_name=name, stored_path=os.path.abspath(path),
                              content_type="application/pdf", size_bytes=len(TINY_PDF),
                              sha256=hashlib.sha256(TINY_PDF).hexdigest())


REQUESTS = [
    # lead, staff, items, note, created days ago, expires in days, uploaded item indexes, revoked
    ("4063", sarah, ["Photos of the fall location", "Store incident report"], "Photos from the day of the fall, if you have them.", 3, 4, [0, 1], False),
    ("4075", david, ["Insurance card (front and back)", "Driver's license"], None, 2, 5, [0], False),
    ("4070", sarah, ["Signed HIPAA authorization"], "New form, the old one expired.", 0, 7, [], False),
    ("4058", maria, ["Photos of the car damage", "Medical bills so far"], None, 9, -2, [], False),
    ("4061", david, ["Pay stubs (last 3 months)"], None, 1, 6, [], True),
]
if not db.query(models.FileRequest).count():
    for num, who, items, note, days, exp, done, revoked in REQUESTS:
        lead, conv = leads[num], lead_convs[num]
        created = ago(days=days, hours=2)
        token = secrets.token_urlsafe(24)
        link_msg = models.Message(
            content=f"{who.first_name} from Davis, Saperstein & Salomon asked for documents. Upload here: "
                    f"{settings.client_base_url.rstrip("/")}/u/{token}",
            timestamp=created, channel="sms", sms_status="delivered", sms_sid=f"SM{uuid.uuid4().hex}",
            conversation_id=conv.id, lead_id=lead.id, sender_id=who.id, is_read=True)
        db.add(link_msg)
        db.flush()
        req = models.FileRequest(token=token, conversation_id=conv.id, lead_id=lead.id, message_id=link_msg.id,
                                 note=note, created_by_user_id=who.id, created_at=created,
                                 expires_at=NOW + dt.timedelta(days=exp),
                                 revoked_at=ago(hours=5) if revoked else None)
        db.add(req)
        db.flush()
        db.add(models.FileRequestEvent(request_id=req.id, kind="sent", at=created, user_id=who.id))
        if done or days > 1:
            db.add(models.FileRequestEvent(request_id=req.id, kind="opened", at=created + dt.timedelta(hours=1),
                                           detail="iPhone · Safari"))
        for pos, name in enumerate(items):
            item = models.FileRequestItem(request_id=req.id, name=name, position=pos)
            db.add(item)
            db.flush()
            if pos in done:
                when = created + dt.timedelta(hours=3 + pos)
                item.received_at = when
                for part in (["front", "back"] if "front and back" in name else [None]):
                    fname = f"{name.split(' (')[0].lower().replace(' ', '_')}{'_' + part if part else ''}.pdf"
                    f = store(req.id, fname)
                    f.item_id, f.uploaded_at = item.id, when
                    db.add(f)
                    db.flush()
                    db.add(models.FileRequestEvent(request_id=req.id, kind="uploaded", at=when, file_id=f.id, detail=fname))
        if len(done) == len(items):
            req.completed_at = created + dt.timedelta(hours=3 + len(items))
        if revoked:
            db.add(models.FileRequestEvent(request_id=req.id, kind="revoked", at=ago(hours=5), user_id=who.id))
        if conv.last_message_at is None or conv.last_message_at.replace(tzinfo=dt.timezone.utc) < created:
            conv.last_message_at = created
    db.commit()

print("Sample data added:")
for label, model in [("staff + clients", models.User), ("leads", models.Lead), ("conversations", models.Conversation),
                     ("text messages", models.Message), ("cases", models.Case), ("team chat messages", models.DirectMessage),
                     ("document requests", models.FileRequest), ("uploaded files", models.RequestFile)]:
    print(f"  {label}: {db.query(model).count()}")
db.close()
