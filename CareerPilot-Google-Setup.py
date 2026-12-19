"""Run locally with Python 3. No dependencies, network API calls or secret logging."""
from pathlib import Path
import json
import os
import re
import tempfile
import webbrowser

FOLDER = Path(__file__).resolve().parent
ORIGIN = "http://127.0.0.1:3000"
CALLBACK = ORIGIN + "/api/oauth/callback"
CONSOLE = "https://console.cloud.google.com"


def configure(folder, email, credential):
    target = Path(folder)
    if not (target / "Start-CareerPilot.cmd").is_file() or not (target / "backend/app/gmail.py").is_file():
        raise ValueError("Select the CareerPilot folder containing Start-CareerPilot.cmd.")
    email = email.strip()
    if not re.fullmatch(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", email):
        raise ValueError("Enter the Google email you added as a test user.")
    path = Path(credential)
    if not path.is_file() or path.suffix.lower() != ".json" or path.stat().st_size > 65536:
        raise ValueError("Select the Google OAuth client JSON file.")
    try:
        info = json.loads(path.read_text(encoding="utf-8-sig"))["web"]
        client, secret = info["client_id"], info["client_secret"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+\.apps\.googleusercontent\.com", client):
            raise ValueError()
        if not re.fullmatch(r"[-a-zA-Z0-9_.~]{10,512}", secret):
            raise ValueError()
    except (KeyError, TypeError, ValueError):
        raise ValueError("Download the JSON for a Web application OAuth client with its client secret.") from None
    redirects = info.get("redirect_uris", [])
    if not isinstance(redirects, list) or CALLBACK not in redirects:
        raise ValueError("Register the exact redirect URI shown here. Save and download the updated JSON.")
    out = target / ".env"
    if out.is_symlink():
        raise ValueError("The .env file is a link. Choose the original local project.")
    previous = out.read_bytes() if out.exists() else None
    text = previous.decode("utf-8-sig") if previous is not None else ""
    updates = {"OWNER_EMAIL": email, "GOOGLE_CLIENT_ID": client, "GOOGLE_CLIENT_SECRET": secret}
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = re.match(r"^\s*(?:export\s+)?(\w+)\s*=\s*(.*)$", line)
        if not match:
            continue
        key, value = match.groups()
        value = value.strip().strip("\"'")
        if key == "PUBLIC_ORIGIN" and value.rstrip("/") != ORIGIN or key == "ENVIRONMENT" and value != "development":
            raise ValueError("This helper only supports CareerPilot's default local Windows configuration.")
        if key == "ENABLE_LIVE" and value.lower() != "false":
            raise ValueError("Pause live automation and set ENABLE_LIVE=false before changing credentials.")
        if key in ("OWNER_EMAIL", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"):
            if key not in updates or value and value != updates[key]:
                raise ValueError("Existing Google credentials differ or are duplicated. Nothing was changed.")
            lines[index] = key + "=" + updates.pop(key)
    if previous is None:
        lines.extend(["ENVIRONMENT=development", "PUBLIC_ORIGIN=" + ORIGIN, "ENABLE_LIVE=false"])
    lines.extend(key + "=" + value for key, value in updates.items())
    content = ("\n".join(lines) + "\n").encode("utf-8")
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=target, prefix=".env.tmp-", delete=False) as f:
            temp = Path(f.name)
            f.write(content)
        if (out.read_bytes() if out.exists() else None) != previous:
            raise ValueError("The configuration changed while saving. Please try again.")
        os.replace(temp, out)
    finally:
        if temp and temp.exists():
            temp.unlink()
    if out.read_bytes() != content:
        raise ValueError("Could not verify the saved settings.")


def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    root = tk.Tk()
    root.title("CareerPilot AI | Google setup")
    root.resizable(False, False)
    panel = ttk.Frame(root, padding=22)
    panel.grid()
    panel.columnconfigure(0, weight=1)
    ttk.Label(panel, text="Connect your Google account", font=("Segoe UI", 16, "bold")).grid(row=0, columnspan=2, sticky="w")
    def note(i, text):
        ttk.Label(panel, text=text, wraplength=540, justify="left").grid(row=i, columnspan=2, sticky="w", pady=(11, 4))
    def link(i, text, route):
        ttk.Button(panel, text=text, command=lambda: webbrowser.open(CONSOLE + route)).grid(row=i, columnspan=2, sticky="ew", pady=2)
    note(1, "1. Choose one Google Cloud project for every step. Use CareerPilot AI as the app name and choose External for personal Gmail.")
    link(2, "Create a Google Cloud project", "/projectcreate")
    link(3, "Configure Google Auth Platform branding", "/auth/branding")
    link(4, "Add your Google email under Audience → Test users", "/auth/audience")
    link(5, "Optional for email features | Enable Gmail API", "/apis/library/gmail.googleapis.com")
    note(6, "2. Create an OAuth client of type Web application. Add this exact Authorized redirect URI, save and download the client JSON.")
    uri = tk.StringVar(value=CALLBACK)
    ttk.Entry(panel, textvariable=uri, state="readonly", width=54).grid(row=7, column=0, sticky="ew")
    def copy():
        root.clipboard_clear()
        root.clipboard_append(CALLBACK)
    ttk.Button(panel, text="Copy URI", command=copy).grid(row=7, column=1, padx=(6, 0))
    link(8, "Open Google Auth Platform → Clients", "/auth/clients")
    note(9, "3. Enter your test user's Google email. The app will only allow this account.")
    email = tk.StringVar()
    ttk.Entry(panel, textvariable=email).grid(row=10, columnspan=2, sticky="ew")
    note(11, "CareerPilot installation folder")
    folder = tk.StringVar(value=str(FOLDER))
    ttk.Entry(panel, textvariable=folder).grid(row=12, column=0, sticky="ew")
    def browse():
        chosen = filedialog.askdirectory(title="Select the folder containing Start-CareerPilot.cmd")
        if chosen:
            folder.set(chosen)
    ttk.Button(panel, text="Browse", command=browse).grid(row=12, column=1, padx=(6, 0))
    note(13, "Choose the JSON to write your local .env file. The secret stays on this computer. This does not enable live applications.")
    def save():
        file = filedialog.askopenfilename(title="Select your Google web client JSON", initialdir=str(Path.home()/"Downloads"), filetypes=[("Google OAuth client", "*.json")])
        if not file:
            return
        try:
            configure(folder.get(), email.get(), file)
        except (UnicodeError, OSError):
            messagebox.showerror("Check access", "Cannot read the JSON or update the local .env file. Check file permissions.")
            return
        except ValueError as e:
            messagebox.showerror("Check settings", str(e))
            return
        messagebox.showinfo("Local configuration saved", "Stop the running CareerPilot terminal with Ctrl+C. Reopen Start-CareerPilot.cmd. Sign out to test Sign in with Google. For email features, go to Integrations → Connect Gmail.")
        root.destroy()
    ttk.Button(panel, text="Choose client JSON and save locally", command=save).grid(row=14, columnspan=2, sticky="ew", pady=6)
    root.mainloop()


if __name__ == "__main__":
    main()
