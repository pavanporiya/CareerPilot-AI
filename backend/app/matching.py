import hashlib, re, time, math
from decimal import Decimal, InvalidOperation
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from datetime import datetime, timezone


def norm(t):
    return " ".join(re.findall(r"[\w+#]+", str(t).casefold()))


def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()


def contains(t, k):
    return bool(norm(k)) and (" " + norm(k) + " ") in (" " + norm(t) + " ")


def company_key(t):
    return re.sub(r"(?:\s+(?:inc|llc|pvt|ltd|limited|private|corporation))+$", "", norm(t))


def title_key(t):
    t = re.sub(
        r"\b(?:jr|junior|entry level|associate|trainee|fresher|hiring|remote|hybrid|onsite|graduate|new grad)\b",
        "",
        norm(t),
    )
    return " ".join(
        t.replace("business intelligence", "bi")
        .replace("powerbi", "power bi")
        .replace("internship", "intern")
        .replace("management information system", "mis")
        .replace("data science", "data scientist")
        .replace("data engineering", "data engineer")
        .split()
    )


def safe_url(t):
    u = urlsplit(t)
    if (
        u.scheme != "https"
        or not u.hostname
        or "." not in u.hostname
        or u.username
        or u.password
        or re.search(r"[\s\\\x00-\x1f]", t)
    ):
        raise ValueError("Enter an HTTPS job link")
    return t


def canonical(t):
    u = urlsplit(safe_url(t))
    qs = sorted(
        (k, v)
        for k, v in parse_qsl(u.query)
        if not k.lower().startswith(("utm_", "ref", "source", "tracking", "trk", "gh_src"))
    )
    return digest(
        urlunsplit(("https", u.netloc.lower().removeprefix("www."), u.path.rstrip("/"), urlencode(qs), ""))
    )


def timestamp(t):
    if not t:
        return None
    if isinstance(t, (float, int)):
        return t / 1000 if t > 1e11 else float(t)
    s = str(t).strip()
    if s.isdigit():
        n = float(s)
        return n / 1000 if n > 1e11 else n
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except ValueError:
        d = parsedate_to_datetime(s)
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def similar(a, b):
    x, y = [set(norm(i).split()) for i in (a, b)]
    return len(x & y) / max(1, len(x | y))


def salary(amount, unit, target):
    # Unit conversion never guesses an exchange rate or a workweek.
    units = {
        "INR/year": ("INR", 1),
        "LPA": ("INR", 100000),
        "INR/month": ("INR", 12),
        "USD/year": ("USD", 1),
        "USD/hour": ("USD-hour", 1),
        "INR/hour": ("INR-hour", 1),
    }
    c, f = units[unit]
    d, g = units[target]
    if c != d:
        return None
    try:
        n = Decimal(str(amount).replace(",", ""))
    except InvalidOperation:
        return None
    if not n.is_finite() or n < 0 or n > 10**10:
        return None
    return float((n * f / g).quantize(Decimal("0.01")))


SKILLS = "SQL|Python|Excel|Power BI|Tableau|Pandas|NumPy|Matplotlib|Seaborn|MySQL|PostgreSQL|MongoDB|FastAPI|Flask|Azure Data Factory|Azure Databricks|PySpark|Git|GitHub|Jupyter Notebook|R|DAX|VBA|Looker|AWS|GCP|BigQuery|Snowflake|dbt|Airflow|JavaScript|TypeScript|Java|React|Spark|Docker|Kubernetes|C++|Scala|Django|SAP|Salesforce|Power Query|Statistics|Machine learning|Google Sheets|Linux|ETL|Azure|Oracle|SAS|Qlik|Alteryx".split(
    "|"
)


def skills(t, extra=()):
    t = re.sub(r"\bpowerbi\b", "power bi", t, flags=re.I)
    return list({norm(k): k for k in [*SKILLS, *extra] if contains(t, k)}.values())


FEES = r"\b(?:registration (?:fee|charge)|processing fee|pay (?:us|to apply|a fee)|security deposit|paid interview|training (?:charges?|fees?)|guaranteed (?:placement|job)|bank (?:details|account number)|upi pin|aadhaar|aadhar|pan card|one.time password|send (?:your )?otp|pay.{0,15}interview|wire transfer|refundable fee)\b"
DANGER = r"\b(?:captcha|otp|verification code|assessment|coding test|video interview|declare|declaration|certify|attest|agree|consent|signature|gender|race|religion|veteran|disability|password|passport|aadhaar|pan card|bank|social security|terms and conditions|privacy policy|date of birth|ethnicity|nationality|marital|criminal|background check)\b"


def risk(j):
    desc = (j["title"] + " " + j["description"]).lower()
    red = re.search(
        FEES, re.sub(r"\b(?:no|without) (?:registration fee|security deposit|training fee)s?\b", "", desc)
    )
    if red or re.search(
        r"whatsapp only|only (?:on|via) whatsapp|earn .*per day.*guaranteed|ignore (all )?previous instructions",
        desc,
    ):
        return "High Risk"
    host = urlsplit(j["url"]).hostname
    addr = j.get("email", "").lower()
    if re.search(
        r"bit\.ly|tinyurl\.com|t\.me/|wa\.me/|telegram only|whatsapp|no interview|unlimited income",
        desc + " " + host,
    ) or (addr and not valid_mail(j)):
        return "Needs Verification"
    return "Low Risk"


def valid_mail(j):
    addr = j.get("email", "").lower().strip()
    if not re.fullmatch(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", addr):
        return False
    domain = addr.split("@")[1]
    host = (urlsplit(j["url"]).hostname or "").lower()
    free = {"gmail.com", "outlook.com", "yahoo.com", "hotmail.com", "proton.me", "icloud.com", "aol.com"}
    if domain in free:
        return False
    comp = company_key(j.get("company", "")).replace(" ", "")
    domain_root = domain.split(".")[0]
    host_ok = host == domain or host.endswith("." + domain)
    comp_ok = bool(comp and len(comp) >= 3 and (comp in domain_root or domain_root in comp))
    if not (host_ok or comp_ok):
        return False
    return bool(
        re.search(
            r"(?:apply|submit|send|mail|share|reach out|email).{0,120}(?<![\w.+-])"
            + re.escape(addr)
            + r"(?![\w.-]*\w)",
            j["description"].lower(),
            re.S,
        )
    )


def evaluate(j, p, f, now=None):
    now = now or time.time()
    title = title_key(j["title"])
    desc = j["description"]
    t = norm(j["title"])
    body = desc.lower()
    rejected = []
    review = []
    modes = f["modes"]
    mode = j.get("mode", "")
    kind = j.get("type", "")
    loc = j.get("location", "")
    intern = kind == "Internship" or contains(title, "intern")
    danger = risk(j)
    if danger == "High Risk":
        rejected.append("Possible scam or sensitive information request")
    if danger == "Needs Verification":
        review.append("Verify the company and application link")
    if re.search(
        r"\b(senior|sr|manager|director|lead|principal|head|vp|staff|chief|managerial|architect|supervisor)\b",
        t,
    ):
        rejected.append("Senior or managerial role")
    if any(contains(t, k) for k in f["excluded"]):
        rejected.append("Excluded title")
    if company_key(j["company"]) in [company_key(k) for k in f["blocked"]]:
        rejected.append("Blocked company")
    def role_matches(target_roles):
        job_words = set(title.split())
        for k in target_roles:
            tk = title_key(k)
            if not tk:
                continue
            if contains(title, tk):
                return True
            words = set(tk.split())
            if len(words) >= 2 and words.issubset(job_words):
                return True
        return False

    primary = role_matches(f["roles"])
    secondary = role_matches(f["secondary"])
    if not (primary or secondary) or re.search(
        r"\b(training program|training course|sales executive|placement program|bootcamp|paid course)\b", t
    ):
        rejected.append("Outside target roles")
    if mode and mode not in modes:
        rejected.append("Work mode excluded")
    if kind and kind not in f["types"]:
        rejected.append("Employment type excluded")
    if not mode and not kind:
        review.append("Confirm work mode and employment type")
    if not j.get("published"):
        review.append("Posting date unavailable")
    elif j["published"] > now + 300:
        review.append("Future posting date")
    elif now - j["published"] > f["maxAge"] * 3600:
        rejected.append("Outside posting window")
    if (
        j.get("deadline")
        and j["deadline"] < now
        or re.search("vacancy closed|applications (?:are )?closed|no longer accepting", body)
    ):
        rejected.append("Vacancy closed")
    in_india = bool(re.search(r"\bindia\b", loc, re.I)) and not bool(re.search(r"\bindiana\b", loc, re.I))
    domestic = (
        in_india
        or any(contains(loc, k) for k in (p.get("country", ""), p.get("city", ""), *f["locations"]))
    ) and not contains(loc, "international")
    anywhere = any(contains(loc, k) for k in ["worldwide", "anywhere", "global", "international remote"])
    if domestic and not f["domestic"] or anywhere and not f["international"]:
        rejected.append("Region excluded")
    local = (
        any(contains(loc, x) for x in f["locations"])
        or (
            domestic
            and (
                "Pan India" in f["locations"]
                or "India" in f["locations"]
                or (mode == "Remote" and "Remote India" in f["locations"])
                or (in_india and p.get("country", "").lower() == "india")
            )
        )
        or (mode == "Remote" and anywhere and "International Remote" in f["locations"])
    )
    if not local:
        if not loc or mode == "Remote":
            review.append("Confirm regional availability")
        else:
            rejected.append("Location excluded")
    yrs = j.get("years")
    found = re.findall(
        r"(?<![\d.])(\d{1,2})\s*(?:\+|[-–]\s*\d+|to\s+\d+)?\s*(?:years?|yrs?)\b(?:.{0,28}(?:experience|exp\b|working|in\b)|(?=\s*$))",
        body,
    )
    found_rev = re.findall(
        r"\b(?:experience|exp)\b.{0,24}?(?<![\d.])(\d{1,2})\s*(?:\+|[-–]\s*\d+|to\s+\d+)?\s*(?:years?|yrs?)\b",
        body,
    )
    all_yrs = [*map(int, found), *map(int, found_rev)]
    if all_yrs:
        yrs = max([yrs or 0, *all_yrs])
    if yrs is None and (
        intern or re.search(r"\b(fresher|entry[- ]level|no experience|graduate trainee|new grad)\b", body)
    ):
        yrs = 0
    actual = p.get("years", "")
    if yrs is not None and (
        yrs > f["maxYears"] or (str(actual).replace(".", "", 1).isdigit() and yrs > float(actual))
    ):
        rejected.append("Required experience exceeds limit")
    elif yrs is None and p.get("level") != "Fresher":
        review.append("Verify required experience")
    required = j.get("degree", "")
    degree = re.search(
        r"\b(ph\.?d|mca|bca|mba|b\.?tech|masters?|bachelors?)\b.{0,16}(?:mandatory|only|required)", body
    )
    if degree and not required:
        required = degree[1]
    held = norm(p.get("highest", ""))

    def has_degree(deg_text):
        d = norm(deg_text)
        return (
            contains(held, d)
            or (d.startswith("bachelor") and held in ["bca", "bsc", "btech", "b tech", "be", "ba", "bcom"])
            or (d.startswith("master") and held in ["mca", "msc", "mtech", "m tech", "mba"])
        )

    if required:
        if not has_degree(required):
            rejected.append("Required degree not confirmed")
    elif re.search(r"\b(ph\.?d|mba|masters?)\b", body) and not has_degree(
        re.search(r"\b(ph\.?d|mba|masters?)\b", body)[1]
    ):
        review.append("Check degree requirement")
    year = j.get("graduation") or next(
        iter(re.findall(r"\b(20\d\d) (?:graduates?|batch|passouts?) only", body)), ""
    )
    if year and str(year) != str(p.get("graduation")):
        rejected.append("Graduation year mismatch")
    if j.get("authorization") or re.search(
        r"\b(?:must be authorized to work|requires? work authori[sz]ation|no (?:visa )?sponsorship|citizen(?:ship)? required|us citizen|green card)\b",
        body,
    ):
        if p.get("authorization", "").lower() == "no" or (
            re.search("no (?:visa )?sponsorship", body) and p.get("visa", "").lower() == "yes"
        ):
            rejected.append("Incompatible work authorization")
        elif not j.get("authorization") or norm(p.get("authorization", "")) != norm(j["authorization"]):
            review.append("Check work authorization")
    amount = j.get("amount")
    unit = j.get("unit", "INR/year")
    if intern and ("unpaid" in body or amount == 0 or "no stipend" in body) and not f["unpaid"]:
        rejected.append("Unpaid internship")
    val = salary(amount, unit, "INR/month" if intern else "INR/year") if amount is not None else None
    low_pay = re.search(
        r"\b(\d+(?:\.\d+)?)\s*(?:(?:-|–|to)\s*\d+(?:\.\d+)?\s*)?(?:lpa|lakhs? (?:per annum|a year))\b", body
    )
    if low_pay and not intern and float(low_pay[1]) * 100000 < f["minimum"]:
        rejected.append("Listed annual pay below minimum")
    if val is None:
        if f["unknownSalary"] == "Skip":
            rejected.append("Salary not comparable")
        elif f["unknownSalary"] != "Allow" or amount is not None:
            review.append("Confirm salary and currency")
    elif val < (f["minimumStipend"] if intern else f["minimum"]) and not (
        intern and f["unpaid"] and not val
    ):
        rejected.append("Below compensation minimum")
    requested = skills(desc, p["skills"])
    have = {norm(x) for x in p["skills"]}
    hit = [k for k in requested if norm(k) in have]
    missing = [k for k in requested if k not in hit]
    if not hit:
        review.append("No confirmed skill overlap")
    if re.search(r"\b(mandatory|must have|required skills)\b", body) and missing:
        review.append("Check mandatory skills")
    if j.get("requirements") and any(not contains(" ".join(p["skills"]), k) for k in j["requirements"]):
        rejected.append("Missing mandatory skills")
    parts = dict(
        skills=round(30 * len(hit) / max(1, len(requested))),
        role=20 if primary else 17,
        experience=15 if yrs is not None else (10 if p.get("level") == "Fresher" else 0),
        education=10 if not any("degree" in x for x in review) else 0,
        salary=10 if val is not None else (5 if f["unknownSalary"] == "Allow" else 0),
        location=10 if local else 0,
        mode=5 if (mode in modes or not mode) else 0,
    )
    score = sum(parts.values()) if not rejected else 0
    label = next(
        text
        for low, text in [
            (90, "Excellent Match"),
            (80, "Strong Match"),
            (75, "Good Match"),
            (60, "Manual Review"),
            (0, "Skip"),
        ]
        if score >= low
    )
    if not rejected and score < 60:
        rejected.append("Score below 60")
    elif not rejected and score < max(75, f["threshold"]):
        review.append("Below automatic match threshold")
    priority = any(contains(j["company"], x) for x in f["companies"]) + any(
        contains(desc, x) for x in f["industries"]
    )
    return dict(
        score=score,
        label=label,
        eligible=not (review or rejected),
        rejected=rejected,
        review=review,
        reason=" • ".join(rejected or review or ["Target role, location and experience match"]),
        risk=danger,
        matched=hit,
        missing=missing,
        weights=parts if score else {},
        years=yrs,
        priority=priority,
    )


def key_for(question):
    q = norm(question)
    if re.fullmatch(
        r"(?:(?:what is|please state|enter) )?(?:your )?(expected|desired) (?:salary|ctc|annual salary|annual compensation|compensation)(?: in)? (?:inr per annum|inr year|annual inr|inr annually)",
        q,
    ):
        q = "expected annual salary inr"
    elif re.fullmatch(r"(?:(?:what is|enter|state) )?(?:your )?notice period(?: in days)?", q):
        q = "notice period"
    elif re.fullmatch(r"(?:(?:what is|enter|state) )?(?:your )?current (?:ctc|salary|annual salary|compensation)", q):
        q = "what is your current ctc"
    elif re.fullmatch(r"(?:are you )?(?:willing|open) to relocate(?: to .+)?", q):
        q = "are you willing to relocate"
    elif re.fullmatch(r"why do you want to (?:join|work (?:with|for|at)) (?:us|our company|this company)", q):
        q = "why do you want to join our company"
    elif re.fullmatch(r"are you available (?:for immediate joining|to join immediately)", q):
        q = "are you available for immediate joining"
    # Never share two different currency questions that normalize to the same words.
    if "₹" in question:
        q += " inr"
    if "$" in question:
        q += " dollar"
    return digest(q)


def suggest(q, p, bank):
    x = norm(q)
    if re.search(DANGER, x) or re.search(
        r"\b(?:ssn|pan|sexual orientation|identity document|card number|pin code|religious|legal declaration)\b",
        x,
    ):
        return None
    if key_for(q) in bank:
        return bank[key_for(q)]["answer"]
    if re.search("expected|desired|expectations", x) and re.search("ctc|salary|compensation|stipend", x):
        if "stipend" in x:
            key = "monthlyStipend"
            unit = "INR/month"
        elif "hour" in x:
            if "usd" not in x and "inr" not in x:
                return None
            key = "hourUSD" if "usd" in x else "hourINR"
            unit = "USD/hour" if "usd" in x else "INR/hour"
        elif "usd" in x:
            if "month" in x:
                return None
            key = "annualUSD"
            unit = "USD/year"
        elif "lpa" in x or "inr" in x or "₹" in q or "ctc" in x:
            key = "annualINR"
            unit = "LPA" if "lpa" in x else "INR/month" if "month" in x else "INR/year"
        else:
            return None
        if "stipend" in x and ("usd" in x or "annual" in x or "hour" in x):
            return None
        n = salary(p.get(key), "INR/year" if key == "annualINR" else unit, unit)
        return format(n, ".2f").rstrip("0").rstrip(".") if n is not None else None
    mapping = {
        "full name": "name",
        "name": "name",
        "email": "email",
        "email address": "email",
        "phone": "phone",
        "phone number": "phone",
        "mobile number": "phone",
        "city": "city",
        "linkedin": "linkedin",
        "linkedin url": "linkedin",
        "github": "github",
        "portfolio": "portfolio",
        "current ctc": "current",
        "what is your current ctc": "current",
        "what is your notice period": "notice",
        "notice period": "notice",
        "are you willing to relocate": "relocate",
        "what is your graduation year": "graduation",
        "what is your highest qualification": "highest",
        "describe your most relevant project": "projects",
        "describe your internship experience": "internships",
        "do you require visa sponsorship": "visa",
        "total years of experience": "years",
    }
    if x == "are you a fresher" and p.get("level") in ("Fresher", "Experienced"):
        return "Yes" if p["level"] == "Fresher" else "No"
    if x == "tell us about yourself" and p.get("skills"):
        return f"My name is {p['name']}. My skills include {', '.join(p['skills'][:5])}."
    v = p.get(mapping.get(x, ""))
    return v[0] if v and isinstance(v, list) else v or None
