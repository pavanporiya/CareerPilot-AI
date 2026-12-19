import os, re, math, httpx
from .matching import skills, similar, contains, norm, safe_url
from .documents import document


def parse(name, content):
    text = document("extract", dict(name=name, content=content)).decode()
    lines = [i.strip(" \t•") for i in text.splitlines() if i.strip()]
    data = {}
    if re.fullmatch(r"[^\W\d_][^\d@|:]{2,60}", lines[0]) and norm(lines[0]) not in (
        "resume",
        "curriculum vitae",
    ):
        data["name"] = lines[0]
    for k, regex in dict(
        email=r"[\w.+-]+@[\w.-]+\.\w+",
        phone=r"(?<!\d)(?:\+?\d{1,3}[- ]?)?(?:\d[ -]?){9,12}\d(?!\d)",
        cgpa=r"CGPA\s*[:=-]?\s*(\d(?:\.\d+)?)",
        city=r"(?:City|Location|Based in)\s*[:=-]?\s*([^\n,|]+)",
        graduation=r"(?:expected|graduation)\D{0,15}(20\d\d)",
        languages=r"Languages?\s*:\s*([^\n]+)",
    ).items():
        m = re.search(regex, text, re.I)
        if m:
            data[k] = m[1] if m.groups() else m[0]
    for url in re.findall(r"https://[^\s|<>]+", text):
        data.setdefault(
            "linkedin" if "linkedin.com/" in url else "github" if "github.com/" in url else "portfolio",
            url.rstrip(".,)"),
        )
    section = None
    headings = {
        "education": "education",
        "academic qualifications": "education",
        "experience": "experience",
        "work experience": "experience",
        "professional experience": "experience",
        "internship": "internships",
        "internships": "internships",
        "internship experience": "internships",
        "projects": "projects",
        "personal projects": "projects",
        "certifications": "certifications",
        "certificates": "certifications",
        "soft skills": "soft",
        "languages": "languages",
        "technical skills": "",
        "skills": "",
        "summary": "",
        "objective": "",
        "interests": "",
    }
    for line in lines:
        if norm(line) in headings:
            section = headings[norm(line)]
            continue
        if section and not line.startswith("https:"):
            key = (
                "internships"
                if section == "experience" and re.search(r"\bintern(ship)?\b", line, re.I)
                else section
            )
            if key in ("languages", "soft"):
                data[key] = (data.get(key, "") + " " + line).strip()
            else:
                data.setdefault(key, []).append(line)
    data["skills"] = skills(text)
    method = "Local extraction"
    if os.getenv("AI_PARSE_RESUME") == "true":
        from . import ai

        try:
            extra = ai.extract(text)
            data = {**data, **extra}
            if extra:
                method = "Grounded suggestions • " + os.getenv("AI_PROVIDER", "")
        except Exception:
            method = "Provider unavailable • local extraction"
    return dict(fields=data, raw=text, method=method)


def vectors(texts):
    """Opt-in embeddings. No generated prose, links, answers or decisions from a model."""
    provider = os.getenv("AI_PROVIDER", "local")
    if provider == "openai":
        r = httpx.post(
            "https://api.openai.com/v1/embeddings",
            headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
            json={"model": os.getenv("EMBED_MODEL", "text-embedding-3-small"), "input": texts},
            timeout=12,
        )
        return [i["embedding"] for i in r.raise_for_status().json()["data"]]
    if provider == "gemini":
        model = "models/" + os.getenv("EMBED_MODEL", "gemini-embedding-2")
        r = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/" + model + ":batchEmbedContents",
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            json={"requests": [{"model": model, "content": {"parts": [{"text": t}]}} for t in texts]},
            timeout=12,
        )
        return [i["values"] for i in r.raise_for_status().json()["embeddings"]]
    if provider == "ollama":
        return (
            httpx.post(
                os.getenv("OLLAMA_URL", "http://127.0.0.1:11434") + "/api/embed",
                json={"model": os.getenv("EMBED_MODEL", "nomic-embed-text"), "input": texts},
                timeout=30,
            )
            .raise_for_status()
            .json()["embeddings"]
        )
    return []


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b)) / max(
        1e-10, math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    )


def build(p, j, m, settings):
    role, firm = j["title"], j["company"]
    desc = j["description"]
    ordered = list(p["skills"])
    projects = list(p["projects"])
    method = "Verified keywords"
    semantic = None
    if settings["tailor"]:
        ordered.sort(key=lambda x: not contains(desc, x))
        projects.sort(key=lambda x: -similar(x, desc))
        if os.getenv("AI_PROVIDER", "local") != "local":
            try:
                texts = [desc[:4500], ", ".join(ordered)[:1500], *[x[:1000] for x in projects[:12]]]
                v = vectors(texts)
                semantic = round(cosine(v[0], v[1]) * 100)
                projects = [
                    x for _, x in sorted(zip([cosine(v[0], y) for y in v[2:]], projects), reverse=True)
                ] + projects[12:]
                method = os.environ["AI_PROVIDER"] + " embeddings"
            except Exception:
                method = "Provider unavailable • keyword fallback"
    focus = ", ".join(m["matched"][:4]) or ", ".join(ordered[:3])
    rows = [
        ["title", p["name"]],
        [
            "text",
            "  |  ".join(filter(None, [p.get("email"), p.get("phone"), p.get("city"), p.get("country")])),
        ],
    ]
    for k in ("linkedin", "github", "portfolio"):
        if p.get(k):
            rows.append(["link", safe_url(p[k])])
    summary = (
        f"Seeking a {role} position. Relevant skills include {focus}."
        if settings["tailor"]
        else p.get("summary", "")
    )
    if summary:
        rows.append(["text", summary])
    for heading, items in [
        ("Technical skills", [", ".join(ordered)]),
        ("Experience", p["experience"]),
        ("Internships", p["internships"]),
        ("Projects", projects),
        ("Education", p["education"]),
        ("Certifications", p["certifications"]),
        ("Languages", [p.get("languages")]),
    ]:
        if any(items):
            rows.extend(
                [["heading", heading.upper()]] + [["text", x.strip().lstrip("•- ")] for x in items if x]
            )
    keywords = m["matched"] + m["missing"]
    data = dict(
        rows=rows,
        method=method,
        semantic=semantic,
        keywords=keywords,
        ats=round(100 * len(m["matched"]) / len(keywords)) if keywords else None,
        before=p["skills"],
        after=ordered,
        originalProjects=p["projects"],
        projects=projects,
        summary=summary,
        subject=f"Application for {role} | {p['name']} | {focus}",
        short=f"Hello {firm} hiring team,\n\nI’m applying for the {role} opening. My relevant skills include {focus}. I’ve attached my resume and would welcome a conversation about your team’s goals.\n\nRegards,\n{p['name']}",
    )
    project = (
        f"One example from my project work is “{' '.join(projects[0].split()[:24])}”. " if projects else ""
    )
    exp = (
        f"My background includes {' '.join((p['internships']+p['experience'])[0].split()[:21])}. "
        if p["internships"] + p["experience"]
        else ""
    )
    letter = f"""Dear {firm} hiring team,

The {role} opening caught my attention because it calls for skills I want to put to work, particularly {focus}. I would welcome the opportunity to bring that experience to {firm} and learn how your team measures success in this role.

{exp}{project}I would be glad to walk you through my approach, including how I would check my assumptions and explain the result to someone who was unfamiliar with the work.

When starting an assignment, my first questions would be what decision the work needs to support and how we will know the result is useful. I would aim to communicate progress early, flag uncertainties, and leave a clear record of what I did so that a colleague could build on it.

I’ve attached my resume for your review. I would appreciate a conversation about the first project you have in mind for the person joining your team and how I could contribute.

Kind regards,
{p['name']}"""
    return data, letter if settings["letter"] else ""
