import os, tempfile, time, io, concurrent.futures
from pathlib import Path
import pytest

root = tempfile.TemporaryDirectory()
os.environ.update(
    DATA_DIR=root.name,
    ENVIRONMENT="test",
    DATABASE_URL="sqlite:///" + (Path(root.name) / "test.db").as_posix(),
    ENABLE_LIVE="false",
    AI_PROVIDER="local",
    EMPLOYERS_JSON="{}",
    PUBLIC_ORIGIN="http://testserver",
)
from fastapi.testclient import TestClient
from backend.app.main import app, rates
from backend.app import scheduler, forms, gmail, matching
from backend.app.workflow import *


@pytest.fixture(scope="session", autouse=True)
def release_database():
    yield
    engine.dispose()
    root.cleanup()


@pytest.fixture(autouse=True)
def reset():
    Base.metadata.drop_all(engine)
    init()
    rates.clear()


@pytest.fixture
def client():
    with TestClient(app, headers={"origin": ORIGIN, "x-careerpilot": "1"}) as cl:
        assert cl.post("/api/login", json={"key": LOGIN_KEY}).is_success
        yield cl


def listing(**changes):
    return Listing(
        **{
            **dict(
                company="Sample",
                title="Data Analyst",
                url="https://sample.example/apply/5",
                location="Ahmedabad",
                mode="Hybrid",
                type="Full-time",
                amount=5,
                unit="LPA",
                years=0,
                description="Work in SQL and Python. Send resume to careers@sample.example",
                email="careers@sample.example",
                published=time.time(),
            ),
            **changes,
        }
    )


def test_auth():
    with TestClient(app) as c:
        assert c.get("/api/state").status_code == 401
        assert c.post("/api/login", json={"key": LOGIN_KEY}).status_code == 403
        assert (
            c.post(
                "/api/login", headers={"origin": ORIGIN, "x-careerpilot": "1"}, json={"key": "wrong"}
            ).status_code
            == 401
        )


def test_first(client):
    x = client.get("/api/state").json()
    assert x["control"]["sandbox"] and not x["jobs"] and not x["gmail"]
    assert client.post("/api/control/live", json={"consent": "AUTHORIZE"}).status_code == 400
    assert client.post("/api/resumes", files={"file": ("test.pdf", b"bad")}).status_code == 400
    assert client.post("/api/jobs", json=listing().model_dump()).is_success
    assert (
        client.post(
            "/api/jobs", json=listing(url="https://sample.example/apply/5?utm_campaign=1").model_dump()
        ).status_code
        == 409
    )
    assert len(client.get("/api/state").json()["jobs"]) == 1


def test_upload(client):
    for ext in ["pdf", "docx"]:
        raw = writing.document(
            ext,
            [["title", "Example User"], ["text", "user@example.com"], ["text", "Python, SQL and Excel"]],
        )
        r = client.post("/api/resumes", files={"file": ("resume." + ext, raw)})
        assert r.is_success, r.text
        assert "SQL" in r.json()["fields"]["skills"]
    s = client.get("/api/state").json()
    s["profile"]["email"] = "user@example.com"
    assert client.post(
        "/api/setup",
        json=dict(
            profile=s["profile"],
            settings=s["settings"],
            preferences=s["preferences"],
            resume=r.json()["id"],
            verified=True,
        ),
    ).is_success
    row = client.post("/api/jobs", json=listing(questions=["Available on Friday?"]).model_dump()).json()
    aid = row["id"]
    path = f"/api/jobs/{aid}"
    assert client.post(path + "/prepare", json={}).is_success
    assert client.get("/api/state").json()["jobs"][0]["question"] == "Available on Friday?"
    assert client.post("/api/answer", json=dict(question="Available on Friday?", answer="Yes")).is_success
    client.post(path + "/prepare", json={})
    d = client.get(path).json()
    assert d["answers"]["Available on Friday?"] == "Yes" and not d["proof"]
    assert 150 <= len(d["letter"].split()) <= 250
    assert client.get(f"/api/file/{aid}/pdf").content.startswith(b"%PDF")
    assert client.get("/api/export/xlsx").content.startswith(b"PK")
    assert b"user@example.com" not in (Path(root.name) / "test.db").read_bytes()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"title": "Senior Data Analyst"},
        {"title": "Sales Rep"},
        {"years": 3},
        {"degree": "MBA"},
        {"graduation": "2024"},
        {"amount": 2.99},
        {"published": time.time() - 86400 * 5},
        {"deadline": time.time() - 60},
        {"description": "You must pay a registration fee"},
        {"type": "Internship", "amount": 0},
    ],
)
def test_hard_filters(kwargs):
    assert evaluate(listing(**kwargs).model_dump(), DEFAULT["profile"], DEFAULT["preferences"])["rejected"]


def test_score():
    m = evaluate(listing().model_dump(), DEFAULT["profile"], DEFAULT["preferences"])
    assert m["eligible"] and sum(m["weights"].values()) == 100
    assert not evaluate(listing(amount=None).model_dump(), DEFAULT["profile"], DEFAULT["preferences"])[
        "eligible"
    ]


def test_units():
    assert matching.salary(5, "LPA", "INR/year") == 500000
    assert matching.salary(5, "LPA", "USD/year") == None
    assert matching.suggest("Expected CTC (LPA)", {"annualINR": "500000"}, {}) == "5"
    assert matching.suggest("Expected annual compensation", {"annualINR": "500000"}, {}) == None
    assert matching.suggest("I agree to the terms", {}, {}) == None
    with pytest.raises(Review):
        forms.validate_field("Consent", "checkbox", "yes")
    with pytest.raises(Review):
        forms.validate_field("Pay", "number", "4–8 LPA")


def test_mail():
    assert gmail.classify("We invite you to an interview")[1] == "Interview"
    assert gmail.classify("Unfortunately you were not selected")[1] == "Rejected"
    assert not matching.valid_mail(listing(email="foo@gmail.com").model_dump())
    assert matching.valid_mail(listing().model_dump())
    assert (
        datetime.fromtimestamp(
            gmail.business(datetime(2026, 12, 18, 9, tzinfo=ZoneInfo("UTC")).timestamp(), 1, "UTC"),
            ZoneInfo("UTC"),
        ).day
        == 21
    )


def test_recovery():
    with Session() as s:
        a = s.get(Application, ingest(s, listing()))
        a.status = "Processing"
        a.reserved = time.time() - 1000
        scheduler.enqueue(s, "report")
        s.commit()
    scheduler.tick()
    scheduler.drain()
    with Session() as s:
        assert s.get(Application, 1).status == "Verification Required"
        assert s.query(Report).count() == 3
        assert s.query(Task).one().state == "Completed"


def activate(s, limit=1):
    c = s.get(Control, 1)
    p = s.get(Profile, 1)
    s.add(Resume(id=1, name="resume.pdf", content="AA==", extracted={}, checksum="xx"))
    s.flush()
    p.verified = True
    p.resume = 1
    c.state = "Running"
    c.sandbox = False
    c.data = {**c.data, "limit": limit, "mode": "Automatic", "email": True}
    s.add(Consent(generation=c.generation, scope=approval_scope(c)))
    s.commit()


def scenarios(monkeypatch):
    monkeypatch.setenv("ENABLE_LIVE", "true")
    monkeypatch.setattr("backend.app.workflow.verify_listing", lambda j: True)
    monkeypatch.setenv(
        "EMPLOYERS_JSON",
        json.dumps(
            {
                k + ".example": {"permission": True, "company": k, "acceptsEmail": True}
                for k in ["one", "two"]
            }
        ),
    )
    monkeypatch.setattr(writing, "document", lambda *args: b"data")
    with Session() as s:
        activate(s)
        for k in ["one", "two"]:
            ingest(
                s,
                listing(
                    company=k,
                    url=f"https://{k}.example/1",
                    email=f"hr@{k}.example",
                    description=f"Python and SQL. To apply send resume to hr@{k}.example",
                ),
                "Employer",
                True,
            )
        s.commit()


def test_cap(monkeypatch):
    scenarios(monkeypatch)
    calls = []

    def receipt(*args):
        calls.append(True)
        return {"message": "fixture-id", "thread": "fixture-thread"}

    monkeypatch.setattr(gmail, "send", receipt)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        list(pool.map(process, [1, 1, 2]))
    with Session() as s:
        assert len(calls) == 1
        assert (
            s.query(Proof).count() == 1
            and s.query(Application).filter(Application.applied != None).count() == 1
        )
        stop(s)
        s.commit()
        assert not enabled(0)


def test_uncertain(monkeypatch):
    scenarios(monkeypatch)

    def uncertain(*args):
        raise Uncertain()

    monkeypatch.setattr(gmail, "send", uncertain)
    process(1)
    process(1)
    process(2)
    with Session() as s:
        assert (
            s.get(Application, 1).status == "Verification Required"
            and s.get(Application, 2).status == "Queued"
        )
        assert not s.query(Proof).count()


def test_emergency(monkeypatch):
    scenarios(monkeypatch)
    with Session() as s:
        stop(s)
        s.commit()
    monkeypatch.setattr(gmail, "send", lambda *args: pytest.fail("unapproved send"))
    process(1)
    with Session() as s:
        assert not s.get(Application, 1).applied


def test_stop_during_job(monkeypatch):
    scenarios(monkeypatch)

    def intercept(*args):
        guard = args[3]
        assert guard()
        with Session() as s:
            stop(s)
            s.commit()
        if not guard():
            raise Review("Cancelled")
        pytest.fail("Guard ignored cancellation")

    monkeypatch.setattr(gmail, "send", intercept)
    process(1)
    with Session() as s:
        assert not s.query(Proof).count()
        assert s.get(Application, 1).status == "Needs Attention"


def test_partial_failure(monkeypatch):
    scenarios(monkeypatch)

    def fail(*args):
        raise RuntimeError("render failure")

    monkeypatch.setattr(writing, "document", fail)
    process(1)
    with Session() as s:
        assert s.get(Application, 1).status == "Failed"
        assert s.get(Application, 1).reserved is None


def test_restart_schedule():
    with Session() as s:
        c = s.get(Control, 1)
        c.state = "Running"
        c.started = midnight(c.data)
        c.data = {**c.data, "schedule": {**c.data["schedule"], "rank": "00:00"}}
        s.commit()
    scheduler.tick()
    scheduler.tick()
    with Session() as s:
        assert s.query(Task).filter_by(name="rank").count() == 1


def test_mock_inbox(monkeypatch):
    scenarios(monkeypatch)
    with Session() as s:
        a = s.get(Application, 1)
        a.thread = "test"
        a.applied = time.time()
        a.status = "Applied"
        gmail.schedule(s, a, {**s.get(Control, 1).data, "followups": True})
        msg = {
            "id": "test",
            "payload": {
                "headers": [
                    dict(name="From", value="HR <hr@one.example>"),
                    dict(name="Subject", value="Interview invitation"),
                ]
            },
            "snippet": "19 December 2026 at 10:00 AM",
        }
        gmail.read_message(s, a, msg, "user@example.com")
        gmail.read_message(s, a, msg, "user@example.com")
        s.commit()
        assert a.reply and a.status == "Interview" and s.query(Message).count() == 1
        assert s.query(Follow).filter_by(status="Cancelled").count() == 2


def test_grounding():
    from backend.app.ai import grounded

    assert grounded("SQL Developer", dict(skills=["SQL", "Java"], name="Not Present")) == {
        "skills": ["SQL"]
    }


def test_clickthrough(client):
    from backend.app.connectors import attribution

    assert attribution("https://in.linkedin.com/jobs/123") == "LinkedIn Jobs"
    assert attribution("https://linkedin.com.example/jobs/123") == "Manual"
    assert (
        client.post("/api/jobs", json={**listing().model_dump(), "url": "javascript:alert(1)"}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/answer", json={"question": "Please provide Aadhaar", "answer": "blocked"}
        ).status_code
        == 400
    )


def test_local_shell():
    from scripts.local import site

    if not (ROOT / "frontend/.next/server/app/index.html").is_file():
        pytest.skip("Run npm run build first")
    with TestClient(site(), headers={"origin": ORIGIN, "x-careerpilot": "1"}) as c:
        assert "CareerPilot AI" in c.get("/").text
        assert c.get("/api/health").is_success
        assert c.get("/api/state").status_code == 401
        assert c.post("/api/login", json={"key": LOGIN_KEY}).is_success
        assert c.get("/api/state").json()["control"]["sandbox"]


def test_gmail_sandbox_block(monkeypatch):
    monkeypatch.setattr(gmail, "headers", lambda: {})
    monkeypatch.setattr(gmail.httpx, "post", lambda *args, **kwargs: pytest.fail("Unapproved transmission"))
    with pytest.raises(Review):
        gmail.send("hr@example.com", "Test", "Sample", lambda: False)


def test_account_removal(client):
    client.post("/api/jobs", json=listing().model_dump())
    assert client.post("/api/delete", json={"confirm": "DELETE"}).is_success
    assert client.get("/api/state").status_code == 401
    with Session() as s:
        assert s.query(Application).count() == 0


def test_employer_refresh(monkeypatch):
    import backend.app.connectors as feeds

    item = listing().model_dump()
    monkeypatch.setenv(
        "EMPLOYERS_JSON",
        json.dumps(
            {
                "sample.example": {
                    "feed": "https://sample.example/jobs",
                    "company": "Sample",
                    "acceptsEmail": True,
                    "permission": True,
                }
            }
        ),
    )
    monkeypatch.setattr(feeds, "fetch", lambda *a: {"jobs": [dict(item, email="")]})
    assert verify_listing(item)
    monkeypatch.setattr(feeds, "fetch", lambda *a: {"jobs": []})
    assert not verify_listing(item)
    monkeypatch.setattr(feeds, "fetch", lambda *a: {"jobs": [dict(item, description="Changed vacancy.")]})
    assert not verify_listing(item)


def test_matching_private():
    assert matching.key_for("Expected annual compensation in INR per annum") == matching.key_for(
        "Desired salary INR per annum"
    )
    assert matching.key_for("Salary in $") != matching.key_for("Salary in ₹")
    assert matching.suggest("Expected CTC in INR", dict(annualINR="450000"), {}) == "450000"
    assert matching.salary(4000, "USD/year", "INR/year") is None
    assert matching.suggest("Salary expectations in USD per hour", dict(hourUSD="12.5"), {}) == "12.5"


def test_mappings():
    class Element:
        def __init__(self, name, kind):
            self.name = name
            self.kind = kind
            self.val = None

        def get_attribute(self, attr):
            return self.name if attr == "name" else self.kind

        def evaluate(self, script):
            if "tagName" in script:
                return "SELECT" if self.kind == "select" else "INPUT"
            return self.name

        def fill(self, v):
            self.val = v

        def set_input_files(self, v):
            self.val = v["buffer"]

        def set_checked(self, v):
            self.val = v

        def select_option(self, label):
            self.val = label

    class Fields:
        def __init__(self, data):
            self.data = data

        def nth(self, i):
            return self.data[i]

        def count(self):
            return len(self.data)

    class Page:
        def locator(self, selector):
            return Fields(elements if selector.startswith("input:visible") else [])

    elements = [
        Element(k, v)
        for k, v in {
            "Full name": "text",
            "Resume": "file",
            "City": "select",
            "Expected CTC in INR": "number",
            "Available": "checkbox",
            "Start date": "date",
        }.items()
    ]
    config = {"fields": {x.name: x.name for x in elements}}
    p = {"name": "Example User", "city": "Pune", "annualINR": "500000"}
    bank = {
        matching.key_for(k): {"answer": v}
        for k, v in {"Available": "Yes", "Start date": "2027-01-01"}.items()
    }
    forms.fill(Page(), config, p, bank, b"example", {})
    assert [x.val for x in elements] == ["Example User", b"example", "Pune", "500000", True, "2027-01-01"]
    elements.append(Element("Legal consent", "checkbox"))
    with pytest.raises(Review):
        forms.fill(Page(), config, p, bank, b"example", {})


def test_discovery_mock(monkeypatch):
    from backend.app import connectors

    monkeypatch.setattr(
        connectors,
        "fetch",
        lambda *args, **kwargs: {
            "jobs": [
                dict(
                    company_name="Test",
                    title="Data Analyst",
                    candidate_required_location="India",
                    url="https://remotive.com/jobs/1",
                    description="SQL and Python for an entry-level position.",
                    publication_date="2026-12-18",
                    id=1,
                )
            ]
        },
    )
    with Session() as s:
        s.get(Integration, 1).config = {"Remotive": True}
        s.commit()
    discover()
    discover()
    with Session() as s:
        assert s.query(Job).count() == 1
        assert not s.query(Job).one().details["trusted"]


def test_cron_tick_and_recovery(client, monkeypatch):
    monkeypatch.setenv("CRON_SECRET", "test-cron-secret-123")
    with TestClient(app) as anon:
        assert anon.post("/api/cron/tick").status_code == 401
        assert anon.post("/api/cron/tick", headers={"Authorization": "Bearer wrong"}).status_code == 401
        r = anon.post("/api/cron/tick", headers={"Authorization": "Bearer test-cron-secret-123"})
        assert r.status_code == 200 and r.json()["ok"]
    st = client.get("/api/state").json()["control"]
    assert st["heartbeat"] is not None
    assert st["workerOnline"] is True
    assert st["dbHealthy"] is True
    assert "completedTasks" in st and "failedTasks" in st and "stuckTasks" in st
    assert "dailySummary" in st

    # Simulate stuck Running task with expired lease
    with Session() as s:
        s.add(Task(slot="stuck-1", name="discover", state="Running", attempts=1, lease=time.time() - 100, generation=0))
        s.commit()
    assert client.post("/api/control/recover", json={}).is_success
    with Session() as s:
        t = s.query(Task).filter_by(slot="stuck-1").one()
        assert t.state in ("Queued", "Completed")


def test_persistent_session_and_logout_all(client):
    with Session() as s:
        row = s.query(Auth).filter_by(kind="session").one()
        assert row.expires - time.time() > 20 * 86400
        # Simulate near-expiry to trigger rolling renewal
        row.expires = time.time() + 86400
        s.commit()
    assert client.get("/api/state").is_success
    with Session() as s:
        row = s.query(Auth).filter_by(kind="session").one()
        assert row.expires - time.time() > 25 * 86400
    assert client.post("/api/logout/all", json={}).is_success
    assert client.get("/api/state").status_code == 401


def test_verified_email_channel_and_answer_normalization():
    with Session() as s:
        c = s.get(Control, 1)
        c.data = {**c.data, "email": True}
        j = listing().model_dump()
        j["trusted"] = False
        assert channel(j, c) == "email"
    assert matching.key_for("Why do you want to work with us?") == matching.key_for(
        "Why do you want to join our company?"
    )


def test_gmail_send_test(client, monkeypatch):
    monkeypatch.setenv("OWNER_EMAIL", "pavanporiya@gmail.com")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "csec")
    with Session() as s:
        s.merge(Mail(id=1, tokens={"refresh_token": "rtok", "email": "pavanporiya@gmail.com"}))
        s.commit()
    monkeypatch.setattr(gmail, "headers", lambda: {"Authorization": "Bearer access"})

    class FakeResp:
        status_code = 200

        def raise_for_status(self):
            return self

        def json(self):
            return {"id": "msg_123", "threadId": "thr_123"}

    monkeypatch.setattr(gmail.httpx, "post", lambda *a, **kw: FakeResp())
    r = client.post("/api/gmail/test", json={})
    assert r.is_success and r.json()["message"] == "msg_123"


def test_matching_variations_and_reevaluate(client):
    prefs = {**DEFAULT["preferences"], "unknownSalary": "Allow"}
    j = listing(
        company="Acme Analytics",
        title="Data & Business Analyst",
        url="https://boards.greenhouse.io/acme/jobs/123",
        location="Remote - India",
        mode="Remote",
        type="Full-time",
        amount=None,
        years=None,
        description="Bachelor's degree in CS. Experience of 0-2 years in SQL and Python. Send resume to careers@acmeanalytics.com.",
        email="careers@acmeanalytics.com",
    ).model_dump()
    m = evaluate(j, DEFAULT["profile"], prefs)
    assert m["eligible"] and m["score"] >= 80
    assert matching.valid_mail(j)
    assert matching.timestamp("Mon, 21 Dec 2026 10:00:00 +0000") is not None

    with Session() as s:
        aid = ingest(s, listing(amount=None))
        assert not s.query(Match).filter_by(job=aid).one().eligible
        s.get(Pref, 1).data = prefs
        s.commit()
    res = client.post("/api/jobs/reevaluate", json={})
    assert res.is_success and res.json()["eligible"] == 1


def test_task_startup_recovery_and_revoke(client, monkeypatch):
    with Session() as s:
        s.add(Task(slot="old-run", name="discover", state="Running", attempts=1, lease=time.time() + 500, generation=0, updated=time.time() - 10))
        s.add(Task(slot="stale-q", name="mail", state="Queued", attempts=0, generation=99))
        s.commit()
    with Session() as s:
        scheduler._BOOT_TIME = time.time()
        n = scheduler.recover_tasks(s, on_startup=True)
        s.commit()
        assert n == 2
        assert s.query(Task).filter_by(slot="old-run").one().state == "Queued"
        assert s.query(Task).filter_by(slot="stale-q").one().state == "Cancelled"

    monkeypatch.setenv("ENABLE_LIVE", "true")
    with Session() as s:
        activate(s)
    assert client.post("/api/answer", json=dict(question="Notice period", answer="Immediate")).is_success
    with Session() as s:
        assert not s.get(Control, 1).sandbox
    assert client.post("/api/control/revoke", json={}).is_success
    st = client.get("/api/state").json()["control"]
    assert st["sandbox"] is True and st["state"] == "Running"


def test_connector_extractors():
    from backend.app.connectors import _extract_salary, _extract_email, listing as mk_listing
    assert _extract_salary("4-6 LPA", "") == (4.0, "LPA")
    assert _extract_salary("", "Stipend ₹20,000/month") == (20000.0, "INR/month")
    assert _extract_email("Apply by sending CV to jobs@acme.io") == "jobs@acme.io"
    assert _extract_email("Send CV to hr@gmail.com") == ""
    row = mk_listing("Acme", "Data Analyst Intern", "Ahmedabad", "https://acme.io/1", "Full time SQL internship. Send resume to hr@acme.io", salary="5 LPA")
    assert row["type"] == "Internship" and row["amount"] == 5.0 and row["email"] == "hr@acme.io"
