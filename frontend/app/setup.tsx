import React, { useState } from "react";
import {
  UploadCloud,
  ArrowRight,
  ArrowLeft,
  Check,
  FileText,
  ShieldCheck,
  Plus,
  Trash2,
  PlugZap,
} from "lucide-react";
import { Button as B } from "../components/ui/button";
import { Data, api, setup, fmt } from "./lib";

export function Field({
  label,
  value,
  onChange,
  type = "text",
  options,
  wide = false,
  required = false,
  ...rest
}: any) {
  const control = {
    "aria-label": label,
    value: value ?? "",
    onChange: (e: any) => onChange(e.target.value),
    required,
    ...rest,
  };
  return (
    <label className={wide ? "wide" : ""}>
      <span>{label}</span>
      {options ? (
        <select {...control}>
          {options.map((x) => (
            <option key={x} value={x}>
              {x || "Choose…"}
            </option>
          ))}
        </select>
      ) : type === "area" ? (
        <textarea rows={4} {...control} />
      ) : (
        <input type={type} {...control} />
      )}
    </label>
  );
}
export function Toggle({ label, value, onChange }: any) {
  return (
    <label className="toggle">
      <span>{label}</span>
      <input
        type="checkbox"
        checked={!!value}
        onChange={(e) => onChange(e.target.checked)}
      />
    </label>
  );
}
function Lists({ label, value, onChange, choices }: any) {
  return (
    <section className="wide">
      <b>{label}</b>
      <div className="flex gap-2 flex-wrap mt-2">
        {choices.map((x) => (
          <button
            className={"chip " + (value.includes(x) ? "chosen" : "")}
            key={x}
            onClick={() =>
              onChange(
                value.includes(x)
                  ? value.filter((y) => y !== x)
                  : [...value, x],
              )
            }
          >
            {x}
          </button>
        ))}
      </div>
    </section>
  );
}
const personal = {
  name: "Full name",
  email: "Email address",
  phone: "Phone number",
  address: "Current address",
  city: "City",
  state: "State",
  country: "Country",
  pin: "Postal code",
  dob: "Date of birth (only if needed)",
  nationality: "Nationality",
  contact: "Preferred contact method",
  linkedin: "LinkedIn URL",
  github: "GitHub URL",
  portfolio: "Portfolio URL",
  languages: "Languages",
  soft: "Soft skills",
  highest: "Highest completed degree",
  graduation: "Graduation year",
  cgpa: "CGPA",
  summary: "Professional summary",
};
const history = {
  skills: "Technical skills",
  education: "Education",
  experience: "Work experience",
  internships: "Internships",
  projects: "Projects",
  certifications: "Certifications",
};
const work = {
  level: "Experience level",
  years: "Total experience in years",
  relevant: "Relevant years",
  employment: "Employment status",
  company: "Current employer",
  designation: "Current title",
  current: "Current CTC",
  expected: "Expected CTC range",
  annualINR: "Exact annual salary · INR",
  stipend: "Stipend range",
  monthlyStipend: "Exact monthly stipend · INR",
  international: "International expectations",
  annualUSD: "Exact annual salary · USD",
  hourUSD: "Hourly rate · USD",
  hourINR: "Hourly rate · INR",
  notice: "Notice period",
  joining: "Earliest start date",
  relocate: "Open to relocation",
  travel: "Open to travel",
  hours: "Working hours",
  authorization: "Work authorization and country",
  visa: "Visa sponsorship required",
  gaps: "Employment gaps",
  availability: "Interview availability",
};
const listPrefs = {
  roles: "Primary roles",
  secondary: "Secondary roles",
  excluded: "Titles to exclude",
  locations: "Preferred locations",
  companies: "Preferred companies",
  blocked: "Blocked companies",
  industries: "Preferred industries",
};
const nums = {
  minimum: "Minimum annual pay · INR",
  minimumStipend: "Minimum monthly stipend · INR",
  maxYears: "Maximum years required",
  threshold: "Minimum match (%)",
  maxAge: "Posting age limit (hours)",
};
const toggles = {
  weekends: "Run on weekends",
  discoverEnabled: "Job discovery",
  matchEnabled: "AI matching",
  tailor: "Tailor resumes",
  letter: "Create cover letters",
  email: "Allow email applications",
  employerApiEnabled: "Official employer APIs",
  followups: "Follow up by email",
  interviewTracking: "Interview & reply tracking",
  notify: "Show recruitment notifications",
  reportEmail: "Email daily report",
};
const stages = [
  "Resume",
  "Personal details",
  "Professional details",
  "Job preferences",
  "Answer bank",
  "Automation",
];
export function Wizard({ ctx, first = 0 }: any) {
  const { s, act, go, toast, busy } = ctx;
  const [step, setStep] = useState(first),
    [draft, setDraft] = useState<Data>(() => structuredClone(setup(s))),
    [resumes, setResumes] = useState(s.resumes),
    [reading, setReading] = useState(false);
  const p = draft.profile,
    f = draft.preferences,
    c = draft.settings;
  const set = (obj, key, v) => {
    obj[key] = v;
    setDraft({ ...draft, verified: false });
  };
  const selected = resumes.find((r) => r.id === draft.resume);
  function selectResume(r) {
    setDraft({
      ...draft,
      profile: { ...p, ...r.fields },
      resume: r.id,
      verified: false,
    });
  }
  async function upload(files) {
    if (!files?.length) return;
    setReading(true);
    try {
      for (const file of Array.from(files) as File[]) {
        const form = new FormData();
        form.append("file", file);
        const r = await api("resumes", form);
        setResumes((old) => [r, ...old.filter((x) => x.id !== r.id)]);
        selectResume(r);
      }
    } catch (e: any) {
      toast(e.message);
    } finally {
      setReading(false);
    }
  }
  const fields = (obj, labels, format = "text") =>
    Object.entries(labels).map(([k, label]) => {
      const lines = format === "list" && k !== "skills",
        multi = ["list", "csv"].includes(format);
      return (
        <Field
          key={k}
          label={label}
          type={
            multi ? "area" : k === "dob" || k === "joining" ? "date" : format
          }
          rows={lines ? 4 : 2}
          wide={lines || k === "roles" || k === "skills"}
          options={
            k === "level"
              ? ["Fresher", "Experienced"]
              : ["travel", "visa", "relocate"].includes(k)
                ? ["", "Yes", "No", "Not applicable"]
                : undefined
          }
          value={multi ? obj[k].join(lines ? "\n" : ",") : obj[k]}
          onChange={(v) => set(obj, k, multi ? v.split(lines ? "\n" : ",") : v)}
        />
      );
    });
  async function save(verify) {
    const body = structuredClone(draft);
    for (const obj of [body.preferences, body.profile])
      for (const k in obj)
        if (Array.isArray(obj[k]))
          obj[k] = obj[k].map((v) => v.trim()).filter(Boolean);
    body.verified = verify;
    if (
      await act(
        "setup",
        body,
        verify ? "Profile confirmed. Sandbox is on." : "Draft saved",
      )
    )
      go("dashboard");
  }
  return (
    <div className="panel formbox">
      <div className="stepper">
        {stages.map((n, i) => (
          <button
            className={step === i ? "current" : ""}
            key={n}
            onClick={() => setStep(i)}
          >
            <i>{i + 1}</i>
            {n}
          </button>
        ))}
      </div>
      <progress max="6" value={step + 1} />
      <h2>{stages[step]}</h2>
      {step === 0 && (
        <>
          <label
            className="drop"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              upload(e.dataTransfer.files);
            }}
          >
            <UploadCloud size={34} />
            <strong>
              {reading
                ? "Reading resume…"
                : "Drop your resume here or browse files"}
            </strong>
            <span>
              PDF or DOCX · 6 MB per file · multiple versions supported
            </span>
            <input
              disabled={reading}
              type="file"
              multiple
              accept=".pdf,.docx"
              onChange={(e) => upload(e.target.files)}
            />
          </label>
          {resumes.map((r) => (
            <button
              className={
                "row choice " + (draft.resume === r.id ? "picked" : "")
              }
              key={r.id}
              onClick={() => selectResume(r)}
            >
              <FileText />
              {r.name}
              {r.id === draft.resume && <Check />}
            </button>
          ))}
          {selected && (
            <details>
              <summary>
                Review extracted text · {selected.method || "Saved resume"}
              </summary>
              <pre>{selected.raw}</pre>
            </details>
          )}
          <p>
            Check each field against your resume. Values missing from the file
            may still show your editable defaults.
          </p>
        </>
      )}
      {step === 1 && (
        <>
          <p>
            Confirm contact details and qualifications. Use one line per entry
            and commas between skills.
          </p>
          <div className="fields">
            {fields(p, personal)}
            {fields(p, history, "list")}
          </div>
        </>
      )}
      {step === 2 && (
        <>
          <p>
            Use “Not applicable” where appropriate. Leave exact pay blank to
            review numeric questions yourself.
          </p>
          <div className="fields">{fields(p, work)}</div>
        </>
      )}
      {step === 3 && (
        <>
          <p>
            Separate multiple values with commas. Changes apply to new and open
            jobs.
          </p>
          <div className="fields">
            {fields(f, listPrefs, "csv")}
            <Lists
              label="Work modes"
              value={f.modes}
              choices={["Remote", "Hybrid", "On-site"]}
              onChange={(v) => set(f, "modes", v)}
            />
            <Lists
              label="Employment types"
              value={f.types}
              choices={[
                "Full-time",
                "Part-time",
                "Contract",
                "Permanent",
                "Internship",
              ]}
              onChange={(v) => set(f, "types", v)}
            />
            {fields(f, nums, "number")}
            <Field
              label="Undisclosed salary"
              options={["Review", "Allow", "Skip"]}
              value={f.unknownSalary}
              onChange={(v) => set(f, "unknownSalary", v)}
            />
            {Object.entries({
              unpaid: "Allow unpaid internships",
              domestic: "Domestic jobs",
              international: "International jobs",
            }).map(([k, v]) => (
              <Toggle
                key={k}
                label={v}
                value={f[k]}
                onChange={(v) => set(f, k, v)}
              />
            ))}
          </div>
        </>
      )}
      {step === 4 && <AnswerBank ctx={ctx} inline />}
      {step === 5 && (
        <>
          <p>
            Saving settings stops automation and clears live permissions. Start
            a sandbox run or authorize live processing on the Auto Apply page.
          </p>
          <div className="fields">
            {fields(
              c,
              {
                limit: "Daily limit (1–50)",
                perSource: "Per-source limit (1–50)",
                first: "First follow-up · business days",
                second: "Second follow-up · business days",
              },
              "number",
            )}
            <Field
              label="Approval mode"
              value={c.mode}
              options={["Manual", "Automatic"]}
              onChange={(v) => set(c, "mode", v)}
            />
            <Field
              label="Time zone"
              value={c.zone}
              onChange={(v) => set(c, "zone", v)}
            />
            {Object.entries(toggles).map(([k, v]) => (
              <Toggle
                key={k}
                label={v}
                value={c[k]}
                onChange={(v) => set(c, k, v)}
              />
            ))}
            <h3 className="wide">Daily schedule</h3>
            {fields(
              c.schedule,
              {
                discover: "Discover",
                deduplicate: "Deduplicate",
                analyze: "Analyze",
                rank: "Rank",
                apply: "Process applications",
                refresh: "Refresh listings",
                remaining: "Process remaining",
                mail: "Check inbox",
                report: "Generate reports",
              },
              "time",
            )}
          </div>
          <div className="info mt-6">
            <ShieldCheck />
            By confirming, I verify my profile and selected resume. Live
            submissions stay off.
          </div>
        </>
      )}
      <div className="row actions">
        {step > 0 && (
          <B variant="outline" onClick={() => setStep(step - 1)}>
            <ArrowLeft />
            Back
          </B>
        )}
        <B
          className="ml-auto"
          variant="ghost"
          disabled={busy || reading}
          onClick={() => save(false)}
        >
          Save draft
        </B>
        <B
          disabled={busy || reading}
          onClick={() => (step === 5 ? save(true) : setStep(step + 1))}
        >
          {step === 5 ? "Confirm profile" : "Continue"}
          <ArrowRight />
        </B>
      </div>
    </div>
  );
}
export function AnswerBank({ ctx, inline = false }: any) {
  const { s, act, busy } = ctx,
    [q, setQ] = useState(""),
    [a, setA] = useState("");
  const bank = Object.fromEntries(s.answers.map((x) => [x.question, x.answer]));
  const list = Array.from(
    new Set([...Object.keys(s.suggestions), ...Object.keys(bank)]),
  );
  return (
    <div className={inline ? "" : "panel formbox"}>
      <p>
        Only approved answers are saved. Review suggestions against the last
        saved profile. Sensitive questions stay manual.
      </p>
      <div className="fields">
        <Field
          label="Question"
          type="area"
          value={q}
          onChange={(v) => {
            setQ(v);
            setA(bank[v] || "");
          }}
        />
        <Field label="Approved answer" type="area" value={a} onChange={setA} />
      </div>
      <div className="row my-4">
        <B
          disabled={busy || !a.trim() || !q.trim()}
          onClick={async () => {
            if (
              await act("answer", { question: q, answer: a }, "Answer approved")
            ) {
              setQ("");
              setA("");
            }
          }}
        >
          <Plus />
          Approve and save
        </B>
        {bank[q] && (
          <B
            variant="danger"
            onClick={() =>
              act("answer", { question: q, answer: "" }, "Removed")
            }
          >
            <Trash2 />
            Remove
          </B>
        )}
      </div>
      {list.map((k) => (
        <button
          className="listItem"
          key={k}
          onClick={() => {
            setQ(k);
            setA(bank[k] || s.suggestions[k] || "");
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        >
          <div>
            <strong>{k}</strong>
            <p>{bank[k] || s.suggestions[k] || "Add an answer"}</p>
          </div>
          <span className="badge">{bank[k] ? "Approved" : "Edit"}</span>
        </button>
      ))}
    </div>
  );
}
export function Integrations({ ctx }: any) {
  const { s, act } = ctx,
    [config, set] = useState(() =>
      Object.fromEntries(s.sources.map((x) => [x.name, x.config])),
    );
  return (
    <div className="stack">
      <section className="panel formbox">
        <h2>Connected services</h2>
        <div className="listItem">
          <div>
            <strong>Google Mail</strong>
            <p>
              {s.gmail
                ? "Connected · recruitment threads"
                : s.google
                  ? "Grant read and send access"
                  : "Set Google OAuth credentials on the server"}
            </p>
          </div>
          {s.gmail ? (
            <div className="row">
              <B
                variant="outline"
                disabled={ctx.busy}
                onClick={() => act("gmail/test", {}, "Test email sent to owner")}
              >
                Send Test Email
              </B>
              <B
                variant="outline"
                onClick={() => act("disconnect", {}, "Gmail disconnected")}
              >
                Disconnect
              </B>
            </div>
          ) : s.google ? (
            <B asChild>
              <a href="/api/oauth/gmail">Connect Gmail</a>
            </B>
          ) : (
            <span className="badge">Setup needed</span>
          )}
        </div>
        <div className="listItem">
          <strong>Resume ranking</strong>
          <span className="badge">
            {s.ai === "local" ? "Local keywords" : s.ai + " · configured"}
          </span>
        </div>
      </section>
      <section className="panel formbox">
        <h2>Discovery sources</h2>
        <p>
          Choose a public feed or enter employer board names separated by
          commas. Saving clears live permission. Use Run now to check
          availability.
        </p>
        {s.sources
          .filter((x) => x.api)
          .map((x) => (
            <section className="listItem" key={x.name}>
              <div>
                <strong>{x.name}</strong>
                <p>
                  {x.status ||
                    (x.available
                      ? x.config
                        ? "Configured · not yet checked"
                        : "Off"
                      : x.key
                        ? "API key required"
                        : "Employer permission and server configuration required")}{" "}
                  {x.checked && fmt(x.checked)}
                </p>
                <small>
                  {x.auto
                    ? "Employer-specific submission rules"
                    : "Manual applications"}
                </small>
              </div>
              {x.board ? (
                <Field
                  label="Board names"
                  placeholder="company-slug"
                  value={config[x.name]}
                  onChange={(v) => set({ ...config, [x.name]: v })}
                />
              ) : x.available ? (
                <Toggle
                  label="Enable"
                  value={config[x.name]}
                  onChange={(v) => set({ ...config, [x.name]: v })}
                />
              ) : (
                <span className="badge">Unavailable</span>
              )}
            </section>
          ))}
        <B
          className="mt-5"
          onClick={() => act("sources", config, "Sources saved")}
        >
          <PlugZap />
          Save sources
        </B>
      </section>
      <section className="panel formbox">
        <h2>Manual links only</h2>
        <p>
          Import the job description and original link. Sign in and complete the
          application on the provider’s website.
        </p>
        <div className="flex flex-wrap gap-2">
          {s.sources
            .filter((x) => !x.api)
            .map((x) => (
              <span key={x.name} className="chip">
                {x.name}
              </span>
            ))}
        </div>
      </section>
    </div>
  );
}
