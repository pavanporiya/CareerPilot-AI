import React, { useState, useEffect } from "react";
import {
  Plus,
  ExternalLink,
  ChevronRight,
  ChevronLeft,
  Download,
  Search,
  List,
  Columns3,
  X,
  Check,
  FileText,
  Filter,
} from "lucide-react";
import { Button as B } from "../components/ui/button";
import { api, attention, compensation, Data, fmt } from "./lib";
import { Field, Toggle } from "./setup";
export function Empty({ title, children }: any) {
  return (
    <div className="empty">
      <div className="glyph">
        <Search size={22} />
      </div>
      <h3>{title}</h3>
      {children}
    </div>
  );
}
export function Badge({ children }: any) {
  return (
    <span
      className={
        "badge " +
        ([
          "Applied",
          "Offer Received",
          "Interview",
          "Matched",
          "Shortlisted",
        ].includes(children)
          ? "green"
          : attention({ status: children })
            ? "amber"
            : children === "Skipped" || children === "Rejected"
              ? "gray"
              : "")
      }
    >
      {children}
    </span>
  );
}
export function Modal({ title, close, children }: any) {
  useEffect(() => {
    const key = (e) => {
      if (e.key === "Escape") close();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  return (
    <div
      className="overlay"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="panel modal"
      >
        <div className="row between stickyTop">
          <h2>{title}</h2>
          <B
            variant="ghost"
            size="icon"
            aria-label="Close dialog"
            onClick={close}
          >
            <X />
          </B>
        </div>
        {children}
      </section>
    </div>
  );
}
export function Import({ ctx }: any) {
  const { act, busy, close, open } = ctx;
  const [v, set] = useState<Data>({ unit: "INR/year" });
  const field = (
    k,
    label,
    type = "text",
    options?: string[],
    required = false,
    wide = false,
  ) => (
    <Field
      key={k}
      {...{ label, type, options, required, wide }}
      value={v[k]}
      onChange={(x) => set({ ...v, [k]: x })}
    />
  );
  return (
    <Modal title="Add a job" close={close}>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const job = { ...v };
          for (const k of ["amount", "years", "published", "deadline"])
            if (!job[k]) delete job[k];
          for (const k of ["published", "deadline"])
            if (job[k]) job[k] = new Date(job[k]).toISOString();
          for (const k of ["questions", "requirements"])
            job[k] = (job[k] || "").split("\n").filter(Boolean);
          const res = await act("jobs", job, "Vacancy analyzed");
          if (res) open(res.id);
        }}
      >
        <p>
          Paste details from the employer’s listing. Imported jobs always
          require manual submission.
        </p>
        <div className="fields">
          {field("company", "Company", "text", undefined, true)}
          {field("title", "Job title", "text", undefined, true)}
          {field("url", "Original HTTPS link", "url", undefined, true, true)}
          {field(
            "description",
            "Job description",
            "area",
            undefined,
            true,
            true,
          )}
          {field("location", "Location")}
          {field("mode", "Work mode", "text", [
            "",
            "Remote",
            "Hybrid",
            "On-site",
          ])}
          {field("type", "Employment type", "text", [
            "",
            "Full-time",
            "Part-time",
            "Contract",
            "Permanent",
            "Internship",
          ])}
          {field("years", "Minimum years", "number")}
          {field("amount", "Minimum listed pay", "number")}
          {field("unit", "Currency and period", "text", [
            "INR/year",
            "LPA",
            "INR/month",
            "USD/year",
            "USD/hour",
            "INR/hour",
          ])}
          {field("published", "Posted (local time)", "datetime-local")}
          {field("deadline", "Deadline (local time)", "datetime-local")}
          <details className="wide">
            <summary>Requirements and application questions</summary>
            <div className="fields">
              {field("degree", "Mandatory degree")}
              {field("graduation", "Required graduation year")}
              {field("authorization", "Work authorization")}
              {field("email", "Published recruiter address", "email")}
              {field("requisition", "Requisition ID")}
              <Toggle
                label="Cover letter required"
                value={v.letterRequired}
                onChange={(x) => set({ ...v, letterRequired: x })}
              />
              {field("requirements", "Mandatory skills · one per line", "area")}
              {field("questions", "Questions · one per line", "area")}
            </div>
          </details>
        </div>
        <div className="row actions">
          <B disabled={busy} className="ml-auto">
            <Plus />
            Analyze job
          </B>
        </div>
      </form>
    </Modal>
  );
}
export function Job({ ctx, id }: any) {
  const { s, act, busy, close, toast } = ctx,
    r = s.jobs.find((x) => x.id === id);
  const [d, set] = useState<Data | null>(null),
    [a, answer] = useState(""),
    [n, notes] = useState(r?.notes || ""),
    [proof, receipt] = useState("");
  const path = "jobs/" + id;
  useEffect(() => {
    api(path)
      .then(set)
      .catch((e) => toast(e.message));
  }, [id, s]);
  if (!r || !d)
    return (
      <Modal title="Application" close={close}>
        <div className="loader" />
      </Modal>
    );
  const m = r.match,
    v = d.documents,
    command = (op, body = {}) =>
      act(path + "/" + op, body, "Application updated");
  return (
    <Modal title={r.title} close={close}>
      <div className="row between">
        <div>
          <h3>{r.company}</h3>
          <p>
            {r.location || "Location unknown"} · {r.source} · #{id}
          </p>
        </div>
        <Badge>{r.status}</Badge>
      </div>
      <div className="info">{r.reason}</div>
      <div className="row my-4">
        <B asChild variant="outline">
          <a href={r.url} target="_blank" rel="noreferrer">
            <ExternalLink />
            Open original job
          </a>
        </B>
        {[
          "Matched",
          "Eligible",
          "Queued",
          "Discovered",
          "Needs Attention",
          "Ready to Submit",
        ].includes(r.status) && (
          <B disabled={busy} onClick={() => command("prepare")}>
            <FileText />
            {!s.control.sandbox &&
            s.settings.mode === "Automatic" &&
            d.channel !== "manual"
              ? "Process live"
              : "Prepare documents"}
          </B>
        )}
        {r.status === "Ready to Submit" && !s.control.sandbox && (
          <B
            disabled={busy}
            onClick={() => {
              if (
                confirm("Authorize one live submission to " + r.company + "?")
              )
                command("approve");
            }}
          >
            Approve submission
          </B>
        )}
        {r.status === "Failed" && !r.applied && (
          <B onClick={() => command("retry")}>Retry preparation</B>
        )}
        {!r.applied &&
          !["Skipped", "Processing", "Verification Required"].includes(
            r.status,
          ) && (
            <B variant="ghost" onClick={() => command("skip")}>
              Skip
            </B>
          )}
      </div>
      {r.question && (
        <div className="subbox">
          <Field label={r.question} type="area" value={a} onChange={answer} />
          <B
            className="mt-2"
            disabled={busy || !a}
            onClick={async () => {
              if (
                await act(
                  "answer",
                  { question: r.question, answer: a },
                  "Answer saved",
                )
              ) {
                answer("");
                await command("prepare");
              }
            }}
          >
            Save answer and resume
          </B>
        </div>
      )}
      <div className="facts">
        {Object.entries({
          Match: m.score + "% · " + m.label,
          Risk: m.risk,
          Compensation: compensation(r),
          Work: (r.mode || "Unknown") + " · " + (r.type || "Unknown"),
          Experience: m.years != null ? m.years + "+ years" : "Unknown",
          Channel: d.channel,
          Posted: fmt(r.published),
          Deadline: fmt(r.deadline),
          Recruiter: r.email || "—",
          Applied: fmt(r.applied),
        }).map(([k, val]) => (
          <div key={k}>
            <small>{k}</small>
            <strong>{val}</strong>
          </div>
        ))}
      </div>
      <p>Matched skills · {m.matched.join(", ") || "None"}</p>
      <p>Missing skills · {m.missing.join(", ") || "None detected"}</p>
      <p>
        {Object.entries(m.weights)
          .map(([k, x]) => k + " " + x)
          .join(" · ")}
      </p>
      <details>
        <summary>Job description</summary>
        <pre>{d.description}</pre>
      </details>
      {v && (
        <>
          <details open>
            <summary>
              Resume ·{" "}
              {v.ats == null
                ? "No keywords"
                : v.ats + "% estimated keyword alignment"}
            </summary>
            <div className="row my-3">
              {["pdf", "docx", "json"].map((ext) => (
                <a
                  key={ext}
                  className="link"
                  href={"/api/file/" + id + "/" + ext}
                >
                  <Download size={14} />
                  {ext === "json" ? "Comparison report" : ext.toUpperCase()}
                </a>
              ))}
              <a className="link" href={"/api/resumes/" + d.resume}>
                Original
              </a>
            </div>
            <p>
              {v.method}{" "}
              {v.semantic != null &&
                "· " + v.semantic + "% semantic similarity"}
            </p>
            <div className="paper">
              {v.rows.map(([k, t], i) => (
                <div className={k} key={i}>
                  {t}
                </div>
              ))}
            </div>
          </details>
          {d.letter && (
            <details>
              <summary>Cover letter</summary>
              <pre>{d.letter}</pre>
              <a className="link" href={"/api/file/" + id + "/txt"}>
                Download letter
              </a>
            </details>
          )}
          <details>
            <summary>Recruiter message and answers</summary>
            <pre>{v.subject + "\n\n" + v.short}</pre>
            {Object.keys(d.answers).map((q) => (
              <p key={q}>
                {q} — {d.answers[q] || "Pending review"}
              </p>
            ))}
          </details>
        </>
      )}
      {d.proof ? (
        <details open>
          <summary>Submission record</summary>
          <pre>{JSON.stringify(d.proof, null, 2)}</pre>
          <Field
            label="Update stage"
            options={["", ...s.responses]}
            value={s.responses.includes(r.status) ? r.status : ""}
            onChange={(status) => status && command("status", { status })}
          />
          <B
            variant="outline"
            className="mt-3"
            onClick={() => command("close")}
          >
            Stop follow-ups
          </B>
        </details>
      ) : (
        r.status !== "Processing" && (
          <details>
            <summary>Record an external confirmation</summary>
            <Field
              label="Actual receipt or confirmation reference"
              value={proof}
              onChange={receipt}
            />
            <B
              className="mt-2"
              disabled={proof.length < 6 || busy}
              onClick={() => command("confirm", { proof })}
            >
              Record receipt
            </B>
          </details>
        )
      )}
      <details>
        <summary>Notes and timeline</summary>
        <Field type="area" label="Private notes" value={n} onChange={notes} />
        <B className="mt-2" onClick={() => command("notes", { text: n })}>
          Save notes
        </B>
        {d.events.map((x, i) => (
          <p key={i}>
            {fmt(x.time)} · {x.text}
          </p>
        ))}
      </details>
    </Modal>
  );
}
export function Tracker({ ctx }: any) {
  const { s, page, open, act, add } = ctx;
  const [search, query] = useState(""),
    [sort, order] = useState(page === "matches" ? "Score" : "Newest"),
    [stage, status] = useState(""),
    [more, filters] = useState(false),
    [from, start] = useState(""),
    [until, end] = useState(""),
    [platform, source] = useState(""),
    [board, kanban] = useState(false),
    [checked, check] = useState<number[]>([]),
    [offset, move] = useState(0);
  const rows = s.jobs
    .filter((x) =>
      page === "attention"
        ? attention(x)
        : page === "matches"
          ? x.match.eligible
          : true,
    )
    .filter(
      (x) =>
        (x.company + " " + x.title + " " + x.location)
          .toLowerCase()
          .includes(search.toLowerCase()) &&
        (!stage || stage === x.status) &&
        (!platform || platform === x.source) &&
        (!from || (x.applied || x.created) * 1000 >= Date.parse(from)) &&
        (!until ||
          (x.applied || x.created) * 1000 < Date.parse(until) + 86400000),
    )
    .sort((a, b) =>
      sort === "Score"
        ? b.match.score - a.match.score
        : sort === "Company"
          ? a.company.localeCompare(b.company)
          : b.id - a.id,
    );
  const list = rows.slice(offset, offset + 12);
  const pick = (id) =>
    check(
      checked.includes(id) ? checked.filter((x) => x !== id) : [...checked, id],
    );
  const ids = checked.length ? checked : rows.map((x) => x.id);
  return (
    <div className="panel tracker">
      <div className="row tools">
        <div className="search">
          <Search size={16} />
          <input
            placeholder="Search company, role or city"
            value={search}
            onChange={(e) => {
              query(e.target.value);
              move(0);
            }}
          />
        </div>
        <select
          aria-label="Sort jobs"
          value={sort}
          onChange={(e) => order(e.target.value)}
        >
          {["Newest", "Score", "Company"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <B variant="outline" onClick={() => filters(!more)}>
          <Filter />
          Filters
        </B>
        <B variant="outline" onClick={() => kanban(!board)}>
          {board ? (
            <>
              <List />
              Table
            </>
          ) : (
            <>
              <Columns3 />
              Kanban
            </>
          )}
        </B>
      </div>
      {more && (
        <div className="fields tools">
          <Field
            label="Status"
            value={stage}
            options={["", ...s.states]}
            onChange={(v) => {
              status(v);
              move(0);
            }}
          />
          <Field
            label="Platform"
            value={platform}
            options={["", ...new Set(s.jobs.map((x) => x.source))]}
            onChange={(v) => {
              source(v);
              move(0);
            }}
          />
          <Field
            label="From"
            type="date"
            value={from}
            onChange={(v) => {
              start(v);
              move(0);
            }}
          />
          <Field
            label="Through"
            type="date"
            value={until}
            onChange={(v) => {
              end(v);
              move(0);
            }}
          />
        </div>
      )}
      {!rows.length ? (
        <Empty
          title={
            page === "attention" ? "You’re all caught up" : "No jobs to show"
          }
        >
          <p>
            {s.jobs.length
              ? "Check filters or return to Discover Jobs."
              : "Add a listing or configure a discovery source."}
          </p>
          <B variant="outline" onClick={add}>
            <Plus />
            Add a job
          </B>
        </Empty>
      ) : (
        <>
          <div className="row tools">
            <span className="mr-auto">
              {checked.length
                ? checked.length + " selected"
                : rows.length + " jobs"}
            </span>
            {checked.length > 0 && (
              <B variant="ghost" size="sm" onClick={() => check([])}>
                Clear selection
              </B>
            )}
            {["csv", "xlsx"].map((x) => (
              <a
                key={x}
                className="link"
                href={"/api/export/" + x + "?ids=" + ids.join(",")}
              >
                <Download size={15} />
                {x.toUpperCase()}
              </a>
            ))}
          </div>
          {board ? (
            <div className="board">
              {s.states
                .filter((x) => rows.some((r) => r.status === x))
                .map((k) => (
                  <section key={k}>
                    <Badge>{k}</Badge>
                    {rows
                      .filter((x) => x.status === k)
                      .map((x) => (
                        <button key={x.id} onClick={() => open(x.id)}>
                          <b>{x.title}</b>
                          <p>
                            {x.company} · {x.match.score}%
                          </p>
                          <small>{x.reason}</small>
                        </button>
                      ))}
                  </section>
                ))}
            </div>
          ) : (
            <>
              <div className="overflow-auto">
                <table>
                  <thead>
                    <tr>
                      <th>
                        <input
                          type="checkbox"
                          aria-label="Select page"
                          checked={
                            !!list.length &&
                            list.every((x) => checked.includes(x.id))
                          }
                          onChange={(e) =>
                            check(e.target.checked ? list.map((x) => x.id) : [])
                          }
                        />
                      </th>
                      {[
                        "Company & role",
                        "Match",
                        "Stage",
                        "Location",
                        "Pay",
                        "Source",
                        "Applied",
                        "Resume",
                        "Letter",
                        "Recruiter",
                        "Next follow-up",
                        "Notes",
                        "Link",
                      ].map((x) => (
                        <th key={x}>{x}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {list.map((x) => (
                      <tr key={x.id}>
                        <td>
                          <input
                            type="checkbox"
                            aria-label={"Select " + x.title}
                            checked={checked.includes(x.id)}
                            onChange={() => pick(x.id)}
                          />
                        </td>
                        <td>
                          <button
                            className="text-left"
                            onClick={() => open(x.id)}
                          >
                            <strong>{x.title}</strong>
                            <small className="block">
                              #{x.id} · {x.company}
                            </small>
                          </button>
                        </td>
                        <td>
                          <b>{x.match.score}%</b>
                        </td>
                        <td>
                          <button onClick={() => open(x.id)}>
                            <Badge>{x.status}</Badge>
                            <small className="block max-w-60 whitespace-normal">
                              {x.reason}
                            </small>
                          </button>
                        </td>
                        <td>{x.location || "—"}</td>
                        <td>{compensation(x)}</td>
                        <td>{x.source}</td>
                        <td>{fmt(x.applied)}</td>
                        <td>
                          {s.docs.some((v) => v.id === x.id) ? (
                            <a
                              className="link"
                              href={"/api/file/" + x.id + "/pdf"}
                            >
                              PDF
                            </a>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td>
                          {s.docs.find((v) => v.id === x.id)?.letter ? (
                            <button onClick={() => open(x.id)}>View</button>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td>{x.email || "—"}</td>
                        <td>
                          {fmt(
                            s.followups.find(
                              (f) => f.id === x.id && f.status === "Scheduled",
                            )?.due,
                          )}
                        </td>
                        <td>{x.notes?.slice(0, 50) || "—"}</td>
                        <td>
                          <a target="_blank" rel="noreferrer" href={x.url}>
                            <ExternalLink size={16} />
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="row tools">
                <span className="mr-auto">
                  {offset + 1}–{offset + list.length} of {rows.length}
                </span>
                <B
                  aria-label="Previous"
                  variant="outline"
                  size="icon"
                  disabled={!offset}
                  onClick={() => move(offset - 12)}
                >
                  <ChevronLeft />
                </B>
                <B
                  aria-label="Next"
                  variant="outline"
                  size="icon"
                  disabled={offset + 12 >= rows.length}
                  onClick={() => move(offset + 12)}
                >
                  <ChevronRight />
                </B>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
