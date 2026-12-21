"""Read-only discovery. Only configured employer feeds can be trusted for outbound work."""

import os, re, json, html, httpx, time
from urllib.parse import urlsplit
from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Literal
from .matching import safe_url, timestamp

MANUAL = "LinkedIn Jobs|Naukri|Indeed|Internshala|Foundit|Shine|Apna|Hirist|Cutshort|Unstop|Freshersworld|Wellfound|Glassdoor|Remote OK|We Work Remotely|Jobicy|Y Combinator Jobs|Workday|BambooHR|Zoho Recruit|Freshteam".split(
    "|"
)


class Listing(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True, allow_inf_nan=False, extra="forbid", str_max_length=25000
    )
    company: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=2, max_length=140)
    url: str = Field(max_length=1800)
    description: str = Field(min_length=12)
    location: str = ""
    mode: Literal["Remote", "Hybrid", "On-site", ""] = ""
    type: Literal["Full-time", "Part-time", "Contract", "Internship", "Permanent", ""] = ""
    amount: float | None = Field(None, ge=0, le=10**10)
    unit: Literal["INR/year", "INR/month", "LPA", "USD/year", "USD/hour", "INR/hour"] = "INR/year"
    salary: str = ""
    years: float | None = Field(None, ge=0, le=100)
    degree: str = ""
    graduation: str = ""
    authorization: str = ""
    published: float | None = None
    deadline: float | None = None
    email: str = Field("", max_length=250)
    requisition: str = Field("", max_length=160)
    questions: list[str] = Field(default_factory=list, max_length=60)
    requirements: list[str] = Field(default_factory=list, max_length=70)
    letterRequired: bool = False

    @field_validator("url")
    @classmethod
    def check(cls, v):
        return safe_url(v)

    @field_validator("title", "company", "email")
    @classmethod
    def safe(cls, v):
        if re.search(r"[\x00-\x1f<>]", v):
            raise ValueError("Invalid text")
        return v

    @field_validator("published", "deadline", mode="before")
    @classmethod
    def dates(cls, v):
        return timestamp(v)


def mapping():
    return json.loads(os.getenv("EMPLOYERS_JSON", "{}"))


def clean(x):
    return " ".join(re.sub(r"<[^>]+>", " ", html.unescape(x or "")).split())


def fetch(url, params=None, headers=None):
    safe_url(url)
    with httpx.stream("GET", url, params=params, headers=headers, timeout=14, follow_redirects=False) as r:
        r.raise_for_status()
        buf = bytearray()
        for chunk in r.iter_bytes():
            buf.extend(chunk)
            if len(buf) > 12000000:
                raise ValueError("Listing response too large")
        return json.loads(buf)


def listing(company, title, loc, url, desc, date=None, ref="", mode="", salary=""):
    desc = clean(desc)[:24000]
    mode = (
        mode
        if mode in ["Remote", "On-site", "Hybrid"]
        else next((k for k in ("Hybrid", "Remote", "On-site") if k.lower() in (loc or "").lower()), "")
    )
    typ = next(
        (
            k
            for k in ["Internship", "Full-time", "Part-time", "Contract", "Permanent"]
            if k.lower() in (title + " " + desc).lower()
        ),
        "",
    )
    return dict(
        company=company,
        title=title,
        location=loc or "",
        url=url,
        description=desc,
        published=date,
        requisition=str(ref or ""),
        mode=mode,
        type=typ,
        salary=salary or "",
    )


def remotive(arg, query):
    for x in fetch("https://remotive.com/api/remote-jobs", {"search": query, "limit": 100})["jobs"]:
        yield listing(
            x["company_name"],
            x["title"],
            x.get("candidate_required_location"),
            x["url"],
            x["description"],
            x.get("publication_date"),
            x["id"],
            "Remote",
            x.get("salary"),
        )


def greenhouse(org, _):
    for x in fetch(f"https://boards-api.greenhouse.io/v1/boards/{org}/jobs", {"content": "true"})["jobs"]:
        yield listing(
            x.get("company_name") or org,
            x["title"],
            x["location"]["name"],
            x["absolute_url"],
            x.get("content"),
            x.get("first_published"),
            x.get("requisition_id") or x["id"],
        )


def lever(org, _):
    for x in fetch(f"https://api.lever.co/v0/postings/{org}", {"mode": "json", "limit": 100}):
        yield listing(
            org,
            x["text"],
            x["categories"].get("location"),
            x["hostedUrl"],
            x.get("descriptionPlain", "") + " " + " ".join(v["content"] for v in x.get("lists", [])),
            x.get("createdAt"),
            x["id"],
            x.get("workplaceType", "").capitalize(),
        )


def ashby(org, _):
    for x in fetch("https://api.ashbyhq.com/posting-api/job-board/" + org)["jobs"]:
        if x.get("isListed", True):
            yield listing(
                org,
                x["title"],
                x["location"],
                x["jobUrl"],
                x["descriptionPlain"],
                x.get("publishedAt"),
                x["id"],
                "Remote" if x.get("isRemote") else "",
            )


def smart(org, _):
    for x in fetch(f"https://api.smartrecruiters.com/v1/companies/{org}/postings", {"limit": 50})[
        "content"
    ]:
        yield listing(
            org,
            x["name"],
            x["location"].get("city"),
            f"https://jobs.smartrecruiters.com/{org}/{x['id']}",
            x.get("jobAd", {}).get("sections", {}).get("jobDescription", {}).get("text")
            or "Full description available on the employer website.",
            x.get("releasedDate"),
            x["id"],
        )


def adzuna(_, query):
    for x in fetch(
        "https://api.adzuna.com/v1/api/jobs/in/search/1",
        dict(
            app_id=os.environ["ADZUNA_ID"],
            app_key=os.environ["ADZUNA_KEY"],
            what=query,
            results_per_page=40,
        ),
    )["results"]:
        yield listing(
            x["company"]["display_name"],
            x["title"],
            x["location"]["display_name"],
            x["redirect_url"],
            x["description"],
            x.get("created"),
            x["id"],
        )


def jsearch(_, query):
    for x in fetch(
        "https://jsearch.p.rapidapi.com/search",
        {"query": query + " in India", "country": "in", "page": 1},
        headers={"x-rapidapi-key": os.environ["JSEARCH_KEY"], "x-rapidapi-host": "jsearch.p.rapidapi.com"},
    )["data"]:
        yield listing(
            x["employer_name"],
            x["job_title"],
            x.get("job_city"),
            x["job_apply_link"],
            x.get("job_description"),
            x.get("job_posted_at_datetime_utc"),
            x["job_id"],
            "Remote" if x.get("job_is_remote") else "",
        )


def arbeitnow(_, query):
    for page in (1, 2):
        data = fetch("https://www.arbeitnow.com/api/job-board-api", {"page": page})
        for x in data.get("data", []):
            yield listing(
                x.get("company_name") or "Company",
                x["title"],
                x.get("location") or ("Remote" if x.get("remote") else ""),
                x["url"],
                x.get("description") or "",
                x.get("created_at"),
                x.get("slug") or x["url"],
                "Remote" if x.get("remote") else "",
            )


def himalayas(_, query):
    data = fetch("https://himalayas.app/jobs/api", {"limit": 50})
    for x in data.get("jobs", []):
        locs = x.get("locationRestrictions") or []
        loc = ", ".join(locs) if locs else "Worldwide"
        yield listing(
            x.get("companyName") or "Company",
            x["title"],
            loc,
            x.get("applicationLink") or x.get("guid") or "",
            x.get("description") or x.get("excerpt") or "",
            x.get("pubDate"),
            x.get("guid") or x.get("title"),
            "Remote",
        )


def employer(org, _):
    cfg = mapping()[org]
    if urlsplit(cfg["feed"]).hostname != org:
        raise ValueError()
    for row in fetch(cfg["feed"])["jobs"][:200]:
        if urlsplit(row["url"]).hostname != org or row["company"] != cfg["company"]:
            continue
        if cfg.get("acceptsEmail") and not row.get("email"):
            found = set(re.findall(r"[\w.+-]+@[\w.-]+\.\w+", row.get("description", "")))
            if len(found) == 1:
                row["email"] = found.pop()
        yield row


CONNECT = {
    "Remotive": remotive,
    "Arbeitnow": arbeitnow,
    "Himalayas": himalayas,
    "Greenhouse": greenhouse,
    "Lever": lever,
    "Ashby": ashby,
    "SmartRecruiters": smart,
    "Adzuna": adzuna,
    "JSearch": jsearch,
    "Employer": employer,
}
KEYS = {"Adzuna": ["ADZUNA_ID", "ADZUNA_KEY"], "JSearch": ["JSEARCH_KEY"]}
BOARDS = ["Greenhouse", "Lever", "Ashby", "SmartRecruiters"]


def capabilities(sources, config):
    result = []
    for name in [*CONNECT, *MANUAL]:
        row = sources.get(name)
        ready = (
            name in CONNECT
            and all(os.getenv(k) for k in KEYS.get(name, []))
            and (name != "Employer" or bool(mapping()))
        )
        result.append(
            dict(
                name=name,
                api=name in CONNECT,
                manual=name != "Employer",
                auto=name == "Employer" and ready,
                key=name in KEYS,
                auth=name in MANUAL or name in KEYS,
                available=ready,
                board=name in BOARDS,
                config=config.get(name, ""),
                checked=row.checked if row else None,
                status=row.status if row else None,
            )
        )
    return result


# Manual adapters recognize a URL for attribution only. They never fetch the URL.
LINKS = {
    "LinkedIn Jobs": ["linkedin.com"],
    "Naukri": ["naukri.com"],
    "Indeed": ["indeed.com", "indeed.co.in"],
    "Internshala": ["internshala.com"],
    "Foundit": ["foundit.in"],
    "Shine": ["shine.com"],
    "Apna": ["apna.co"],
    "Hirist": ["hirist.tech", "hirist.com"],
    "Cutshort": ["cutshort.io"],
    "Unstop": ["unstop.com"],
    "Freshersworld": ["freshersworld.com"],
    "Wellfound": ["wellfound.com"],
    "Glassdoor": ["glassdoor.co.in", "glassdoor.com"],
    "Remote OK": ["remoteok.com"],
    "We Work Remotely": ["weworkremotely.com"],
    "Himalayas": ["himalayas.app"],
    "Jobicy": ["jobicy.com"],
    "Y Combinator Jobs": ["ycombinator.com", "workatastartup.com"],
    "Workday": ["myworkdayjobs.com"],
    "BambooHR": ["bamboohr.com"],
    "Zoho Recruit": ["zohorecruit.com", "zohorecruit.in"],
    "Freshteam": ["freshteam.com"],
    "Greenhouse": ["greenhouse.io"],
    "Ashby": ["ashbyhq.com"],
    "Lever": ["lever.co"],
    "SmartRecruiters": ["smartrecruiters.com"],
    "Remotive": ["remotive.com"],
}


def attribution(url):
    host = urlsplit(url).hostname
    return next(
        (
            name
            for name, suffixes in LINKS.items()
            if any(host == d or host.endswith("." + d) for d in suffixes)
        ),
        "Manual",
    )
