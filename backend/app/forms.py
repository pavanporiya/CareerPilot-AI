"""Explicit per-employer field allowlists. Unknown controls always go to review."""

import re
from urllib.parse import urlsplit
from .matching import suggest, DANGER, norm


class Review(Exception):
    pass


class Uncertain(Exception):
    pass


def allowed(url, host, cfg):
    u = urlsplit(url)
    return (
        u.scheme == "https"
        and u.netloc == host
        and not u.fragment
        and not u.query
        and ".." not in u.path
        and "%" not in u.path
        and u.path.startswith(cfg.get("path", "/apply/"))
    )


def validate_field(label, kind, value):
    if not value or re.search(DANGER, norm(label)):
        raise Review(label)
    if kind == "number" and not re.fullmatch(r"\d+(?:\.\d+)?", value):
        raise Review(label)
    if kind == "date" and not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        raise Review(label)
    if kind in ["radio", "checkbox"] and value.casefold() not in ("yes", "no", "true", "false"):
        raise Review(label)
    return value


def fill(page, config, p, bank, pdf, answers):
    if page.locator('iframe,[contenteditable=true],[class*="captcha" i]').count():
        raise Review("Embedded verification or interactive field")
    inputs = page.locator("input:visible, textarea:visible, select:visible, input[type=file]:not(:visible)")
    for idx in range(inputs.count()):
        el = inputs.nth(idx)
        name = el.get_attribute("name")
        kind = (el.get_attribute("type") or "").lower()
        if kind in ("hidden", "button", "submit", "reset"):
            continue
        label = config.get("fields", {}).get(name)
        actual = el.evaluate(
            "(e)=>[e.labels?.[0]?.innerText,e.getAttribute('aria-label'),e.placeholder].filter(Boolean).join(' ')"
        )
        if not label or re.search(DANGER, norm(actual + " " + label + " " + str(name))):
            raise Review(actual or name or "Unmapped question")
        if len(actual) > 500 or (
            actual and norm(actual) != norm(config.get("labels", {}).get(name, label))
        ):
            raise Review("Field wording changed. Review on employer site.")
        if kind == "file":
            if label != "Resume":
                raise Review(label)
            el.set_input_files({"name": "Resume.pdf", "mimeType": "application/pdf", "buffer": pdf})
            answers[label] = "Resume.pdf"
            continue
        value = validate_field(label, kind, suggest(label, p, bank))
        answers[label] = value
        if kind == "checkbox":
            el.set_checked(value.lower() in ["true", "yes"])
        elif kind == "radio":
            if (el.get_attribute("value") or "").lower() == value.lower():
                el.check()
        elif el.evaluate("e=>e.tagName") == "SELECT":
            el.select_option(label=value)
        elif kind in ("", "text", "email", "tel", "url", "number", "date"):
            el.fill(value)
        else:
            raise Review(label)
    if page.locator("input:invalid,select:invalid,textarea:invalid").count():
        raise Review("Form validation failed")
    for name, label in config.get("fields", {}).items():
        if not re.fullmatch(r"[\w. \[\]-]{1,160}", name):
            raise Review("Invalid field mapping")
        radio = page.locator('input[type=radio][name="' + name + '"]')
        if radio.count() and not any(
            el.is_checked() and (el.get_attribute("value") or "").lower() == answers.get(label, "").lower()
            for el in radio.all()
        ):
            raise Review(label)


def submit(url, host, cfg, p, bank, pdf, guard, answers):
    if not allowed(url, host, cfg) or not cfg.get("permission") or not cfg.get("proof"):
        raise Review("Manual application required")
    from playwright.sync_api import sync_playwright

    started = False
    transmitted = False
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(service_workers="block")
            page.set_default_timeout(6000)

            def restrict(route):
                nonlocal transmitted
                req = route.request
                u = urlsplit(req.url)
                if u.scheme != "https" or u.netloc != host:
                    return route.abort()
                if req.method != "GET":
                    if (
                        transmitted
                        or not started
                        or req.method != "POST"
                        or u.path != cfg.get("submitPath")
                        or not guard()
                    ):
                        return route.abort()
                    transmitted = True
                return route.continue_()

            page.route("**/*", restrict)
            page.goto(url, wait_until="domcontentloaded")
            for step in cfg["steps"]:
                if not allowed(page.url, host, cfg) or not guard():
                    raise Review("Stopped or unexpected navigation")
                if re.search(
                    r"captcha|otp verification|coding test|assessment|i certify|i agree|one.time password",
                    page.locator("body").inner_text(),
                    re.I,
                ):
                    raise Review("Personal verification required")
                fill(page, step, p, bank, pdf, answers)
                if step.get("next"):
                    page.locator(step["next"]).click()
            if not guard() or "Resume" not in answers:
                raise Review("Stop requested or resume field missing")
            if page.locator(cfg["proof"]).count():
                raise Review("Ambiguous confirmation")
            started = True
            with page.expect_response(
                lambda r: r.request.method == "POST" and r.url == "https://" + host + cfg["submitPath"]
            ) as response:
                page.locator(cfg["submit"]).click()
            proof = page.locator(cfg["proof"]).inner_text().strip()
            if not response.value.ok or not proof or not re.fullmatch(cfg["proofRegex"], proof):
                raise Uncertain()
            return {"confirmation": proof[:500], "url": page.url}
        except Exception as e:
            if started:
                raise Uncertain() from e
            raise
        finally:
            browser.close()
