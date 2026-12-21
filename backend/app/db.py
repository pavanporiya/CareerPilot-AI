import json, os, secrets, time
from pathlib import Path
from cryptography.fernet import Fernet
from dotenv import load_dotenv
from sqlalchemy import (
    Column as C,
    Integer as I,
    String as S,
    Text,
    Boolean as B,
    Float as F,
    ForeignKey as FK,
    UniqueConstraint as Unique,
    create_engine,
    event,
    select,
    LargeBinary,
)
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.types import TypeDecorator

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
DEFAULT = json.loads(Path(__file__).with_name("defaults.json").read_text(encoding="utf-8"))
PROD = os.getenv("ENVIRONMENT") == "production"
HOME = Path(os.getenv("DATA_DIR", ROOT / ".local"))
HOME.mkdir(exist_ok=True, parents=True)
ORIGIN = os.getenv("PUBLIC_ORIGIN", "http://127.0.0.1:3000").rstrip("/")
_raw_db = os.getenv("DATABASE_URL", "").strip()
if _raw_db.startswith("postgres://"):
    _raw_db = "postgresql+psycopg://" + _raw_db[len("postgres://"):]
elif _raw_db.startswith("postgresql://"):
    _raw_db = "postgresql+psycopg://" + _raw_db[len("postgresql://"):]
DB = _raw_db or "sqlite:///" + (HOME / "pilot.db").as_posix()
if PROD and (
    not ORIGIN.startswith("https://") or not DB.startswith("postgresql") or not os.getenv("OWNER_EMAIL")
):
    raise RuntimeError("Set a TLS origin, owner email and PostgreSQL URL")


def secret(name, create):
    if os.getenv(name):
        return os.environ[name]
    if PROD:
        raise RuntimeError(f"Set {name}")
    f = HOME / name
    if not f.exists():
        try:
            with f.open("x") as w:
                w.write(create())
            f.chmod(0o600)
        except FileExistsError:
            pass
    return f.read_text().strip()


box = Fernet(secret("DATA_KEY", lambda: Fernet.generate_key().decode()).encode())
LOGIN_KEY = "" if PROD else secret("LOCAL_KEY", lambda: secrets.token_urlsafe(32))


class Private(TypeDecorator):
    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return box.encrypt(json.dumps(value, ensure_ascii=False).encode()) if value is not None else None

    def process_result_value(self, value, dialect):
        return json.loads(box.decrypt(value)) if value is not None else None


engine = create_engine(
    DB,
    pool_pre_ping=True,
    **({"connect_args": {"check_same_thread": False, "timeout": 15}} if DB.startswith("sqlite") else {}),
)
if DB.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def pragma(conn, *_):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")


Session = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()


def link(table, **kw):
    return C(I, FK(table + ".id", ondelete="CASCADE"), nullable=False, index=True, **kw)


class Row(Base):
    __abstract__ = True
    id = C(I, primary_key=True)
    created = C(F, default=time.time, nullable=False, index=True)
    updated = C(F, default=time.time, onupdate=time.time, nullable=False)


class User(Row):
    __tablename__ = "users"
    subject = C(S, unique=True)
    revision = C(I, default=0)


class Owned(Row):
    __abstract__ = True
    owner = link("users", default=1)


class Auth(Owned):
    __tablename__ = "sessions"
    digest = C(S, unique=True)
    expires = C(F)
    kind = C(S)


class Profile(Owned):
    __tablename__ = "candidate_profiles"
    data = C(Private)
    verified = C(B, default=False)
    resume = C(I, FK("resumes.id", ondelete="SET NULL"))


class Resume(Owned):
    __tablename__ = "resumes"
    name = C(Private)
    content = C(Private)
    extracted = C(Private)
    checksum = C(S, unique=True)


class Pref(Owned):
    __tablename__ = "job_preferences"
    data = C(Private)


class Control(Owned):
    __tablename__ = "automation_settings"
    data = C(Private)
    sandbox = C(B, default=True)
    state = C(S, default="Stopped")
    generation = C(I, default=0)
    heartbeat = C(F)
    cron_at = C(F)
    started = C(F)


class Consent(Owned):
    __tablename__ = "consent_records"
    generation = C(I)
    scope = C(Private)
    revoked = C(F)


class Source(Owned):
    __tablename__ = "job_sources"
    name = C(S, unique=True)
    config = C(Private)
    checked = C(F)
    status = C(S)


class Integration(Owned):
    __tablename__ = "integration_settings"
    name = C(S, unique=True)
    config = C(Private)


class Company(Owned):
    __tablename__ = "companies"
    name = C(S)
    key = C(S, unique=True)


class Job(Owned):
    __tablename__ = "jobs"
    company_id = link("companies")
    source = link("job_sources")
    title = C(S)
    url = C(Text)
    canonical = C(S, unique=True)
    signature = C(S, unique=True)
    external = C(S, unique=True)
    details = C(Private)
    published = C(F, index=True)


class Match(Row):
    __tablename__ = "job_matches"
    job = link("jobs", unique=True)
    score = C(I, index=True)
    eligible = C(B)
    info = C(Private)


class Application(Owned):
    __tablename__ = "applications"
    job = link("jobs", unique=True)
    status = C(S, index=True)
    applied = C(F, index=True)
    reserved = C(F, index=True)
    key = C(S, unique=True)
    thread = C(S, index=True)
    reason = C(Private)
    notes = C(Private)
    reply = C(B, default=False)
    closed = C(B, default=False)
    question = C(Private)


class Proof(Row):
    __tablename__ = "application_proofs"
    app = link("applications", unique=True)
    evidence = C(Private)


class Version(Row):
    __tablename__ = "resume_versions"
    app = link("applications", unique=True)
    resume = link("resumes")
    data = C(Private)


class Letter(Row):
    __tablename__ = "cover_letters"
    app = link("applications", unique=True)
    body = C(Private)


class Answer(Owned):
    __tablename__ = "answer_bank"
    key = C(S, unique=True)
    data = C(Private)


class Submitted(Row):
    __tablename__ = "application_answers"
    app = link("applications", unique=True)
    data = C(Private)


class Mail(Owned):
    __tablename__ = "email_accounts"
    tokens = C(Private)


class Message(Owned):
    __tablename__ = "email_messages"
    app = link("applications")
    remote = C(S, unique=True)
    category = C(S)
    data = C(Private)


class Follow(Row):
    __tablename__ = "follow_ups"
    app = link("applications")
    ordinal = C(I)
    due = C(F, index=True)
    status = C(S)
    remote = C(S)
    __table_args__ = (Unique("app", "ordinal"),)


class Interview(Row):
    __tablename__ = "interviews"
    app = link("applications")
    details = C(Private)


class Log(Owned):
    __tablename__ = "activity_logs"
    app = C(I, FK("applications.id", ondelete="CASCADE"), index=True)
    text = C(Private)


class Notice(Owned):
    __tablename__ = "notifications"
    text = C(Private)
    seen = C(B, default=False)


class Error(Owned):
    __tablename__ = "error_logs"
    detail = C(Private)


class Run(Owned):
    __tablename__ = "automation_runs"
    name = C(S)
    state = C(S)
    ended = C(F)


class Task(Owned):
    __tablename__ = "automation_tasks"
    slot = C(S, unique=True)
    name = C(S)
    state = C(S, index=True)
    attempts = C(I, default=0)
    lease = C(F)
    generation = C(I)
    error = C(Text)
    started = C(F)
    ended = C(F)


class Report(Owned):
    __tablename__ = "daily_reports"
    period = C(S, unique=True)
    data = C(Private)
    emailed = C(B, default=False)


SECTIONS = {
    k: type(k.title(), (Owned,), dict(__tablename__=table, value=C(Private)))
    for k, table in dict(
        education="education",
        experience="work_experience",
        internships="internships",
        projects="projects",
        skills="skills",
        certifications="certifications",
        blocked="blocked_companies",
    ).items()
}


def save_sections(s, data):
    for k, model in SECTIONS.items():
        if k in data:
            s.query(model).delete()
            s.add_all(model(value=v) for v in data[k] if v.strip())


def section(s, k):
    return list(s.scalars(select(SECTIONS[k].value).order_by(SECTIONS[k].id)))


def profile(s):
    return {**s.get(Profile, 1).data, **{k: section(s, k) for k in SECTIONS if k != "blocked"}}


def preferences(s):
    return {**s.get(Pref, 1).data, "blocked": section(s, "blocked")}


def log(s, text, app=None, notice=False):
    s.add(Log(text=text, app=app))
    if notice:
        s.add(Notice(text=text))


def lock(s):
    # Serialize reservations, consent changes and imports across API/worker processes.
    s.query(User).filter_by(id=1).update({User.revision: User.revision + 1})
    s.expire_all()


def seed(s):
    if s.get(User, 1):
        return
    s.add(User(id=1))
    s.flush()
    for model, key in ((Profile, "profile"), (Pref, "preferences"), (Control, "settings")):
        data = DEFAULT[key]
        s.add(model(id=1, data={k: v for k, v in data.items() if k not in SECTIONS}))
        save_sections(s, data)
    s.add(Integration(id=1, name="feeds", config={}))
    s.commit()


def init():
    if not PROD:
        Base.metadata.create_all(engine)
    with Session() as s:
        seed(s)
