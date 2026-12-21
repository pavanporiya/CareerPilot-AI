import React, { useState, useEffect } from "react";
import {
  BriefcaseBusiness,
  ScanSearch,
  Send,
  Target,
  ArrowRight,
  ArrowUpRight,
  Link2,
  Pause,
  Play,
  OctagonX,
  Activity,
  CalendarDays,
  Clock3,
  CheckCircle2,
  CloudUpload,
  ShieldCheck,
  ChevronRight,
  Timer,
  Radio,
  ChartNoAxesCombined,
} from "lucide-react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  BarChart,
  Bar,
} from "recharts";
import { Button as B } from "../components/ui/button";
import { api, attention, fmt, bucket } from "./lib";
import { Badge, Empty } from "./jobs";
import { Field } from "./setup";

export function Flight() {
  return (
    <svg aria-hidden viewBox="0 0 420 180" fill="none" className="flight">
      <defs>
        <linearGradient id="wing" x1="0" y1="0" x2=".9" y2="1">
          <stop stopColor="#8CB6FF" />
          <stop offset="1" stopColor="#2861F6" />
        </linearGradient>
        <linearGradient id="shade" x1="0" y1=".5" x2="1" y2="1">
          <stop stopColor="#356AFF" />
          <stop offset="1" stopColor="#1538A6" />
        </linearGradient>
        <linearGradient id="light">
          <stop stopColor="#FEFFFF" />
          <stop offset="1" stopColor="#C7DEFF" />
        </linearGradient>
      </defs>
      <circle cx="294" cy="89" r="136" stroke="#7DA6FC" strokeOpacity=".2" />
      <circle cx="294" cy="89" r="113" stroke="#7DA6FC" strokeOpacity=".22" />
      <circle cx="294" cy="89" r="91" fill="#A7C6FF" opacity=".2" />
      <path
        d="M-15 158C42 162 137 148 129 110C122 77 72 119 118 134C148 143 180 124 210 99"
        stroke="#729AF8"
        strokeWidth="2"
        strokeDasharray="5 6"
        strokeLinecap="round"
      />
      <path d="M175 78L350 22 243 98Z" fill="url(#wing)" />
      <path d="M243 98L350 22 232 143Z" fill="#173586" />
      <path d="M227 94L350 22 232 143Z" fill="url(#shade)" />
      <path d="M232 143L252 104 273 119Z" fill="#153CBA" />
      <path d="M246 102L350 22 302 151Z" fill="url(#wing)" />
      <path
        d="M175 78L350 22 227 94 209 89 302 44Z"
        fill="url(#light)"
        opacity=".77"
      />
      <path d="M246 102L350 22 259 106Z" fill="white" opacity=".6" />
      <g fill="#fff" opacity=".8">
        <path d="M87 64a10 10 0 0 1 11-11 16 16 0 0 1 31 2 10 10 0 0 1 14 9Z" />
        <path d="M332 126a15 15 0 0 1 16-15 23 23 0 0 1 44 3 13 13 0 0 1 21 12Z" />
      </g>
      <path
        d="M171 30l2 7 7 2-7 2-2 7-2-7-7-2 7-2ZM370 62l2 6 6 2-6 2-2 6-2-6-6-2 6-2ZM192 137l1 5 5 1-5 2-1 5-2-5-5-2 5-1Z"
        fill="#6494F8"
      />
    </svg>
  );
}
export function Metrics({ ctx, all = false }: any) {
  const { s, go } = ctx,
    rows = s.jobs,
    today = s.control.today,
    applied = rows.filter((x) => x.applied),
    eligible = rows.filter((x) => x.match.eligible),
    count = (k) => rows.filter((x) => x.status === k).length;
  const pct = (n, t) => (t ? Math.round((n * 100) / t) + "%" : "—");
  const cards: any[] = [
    [
      "Jobs discovered",
      rows.filter((x) => x.created >= today).length,
      BriefcaseBusiness,
      "blue",
      "discover",
      "Today",
    ],
    [
      "Eligible jobs",
      eligible.filter((x) => x.created >= today).length,
      ScanSearch,
      "mint",
      "matches",
      "Today",
    ],
    [
      "Applications today",
      applied.filter((x) => x.applied >= today).length,
      Send,
      "purple",
      "applications",
      "Confirmed",
    ],
    [
      "Average match",
      rows.length
        ? Math.round(
            rows.reduce((a, x) => a + x.match.score, 0) / rows.length,
          ) + "%"
        : "—",
      Target,
      "orange",
      "matches",
      "All jobs",
    ],
  ];
  if (all)
    cards.push(
      ...[
        ["Total applications", applied.length],
        [
          "Pending",
          rows.filter((x) => !x.applied && x.status !== "Skipped").length,
        ],
        ["Shortlisted", count("Shortlisted")],
        ["Interviews", count("Interview")],
        ["Offers", count("Offer Received")],
        ["Rejections", count("Rejected")],
        [
          "Response rate",
          pct(applied.filter((x) => x.reply).length, applied.length),
        ],
        ["Interview conversion", pct(count("Interview"), applied.length)],
      ].map(([label, n]) => [
        label,
        n,
        Activity,
        "blue",
        "applications",
        "All time",
      ]),
    );
  return (
    <div className="metrics">
      {(all === "extra" ? cards.slice(4) : cards).map(
        ([name, n, Icon, color, dest, caption]) => (
          <button className="panel metric" onClick={() => go(dest)} key={name}>
            <div className="row between">
              <span className={"glyph " + color}>
                <Icon size={19} />
              </span>
              <ArrowUpRight className="corner" size={16} />
            </div>
            <span>{name}</span>
            <div className="row between">
              <strong>{n}</strong>
              <small>{caption}</small>
            </div>
          </button>
        ),
      )}
    </div>
  );
}
export function Trend({ ctx }: any) {
  const { s } = ctx,
    [range, set] = useState(7),
    rows = s.jobs;
  const series = Array.from({ length: range }, (_, i) => {
    let t = s.control.today - (range - i - 1) * 86400;
    const at = (x) => x >= t && x < t + 86400;
    return {
      name: new Date(t * 1000).toLocaleDateString("en-US", {
        [range === 7 ? "weekday" : "day"]: range === 7 ? "short" : "numeric",
        timeZone: s.settings.zone,
      }),
      Discovered: rows.filter((x) => at(x.created)).length,
      Applied: rows.filter((x) => at(x.applied)).length,
    };
  });
  return (
    <div className="panel chart">
      <div className="row between">
        <h3>Application activity</h3>
        <select
          value={range}
          aria-label="Chart date range"
          onChange={(e) => set(+e.target.value)}
        >
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
        </select>
      </div>
      <div className="legend">
        <i />
        Discovered
        <i />
        Applied
      </div>
      <div className="chartarea">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={series}
            margin={{ left: -26, right: 12, top: 10, bottom: 0 }}
          >
            <defs>
              <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
                <stop stopColor="#4574f9" stopOpacity=".22" />
                <stop offset="1" stopColor="#4574f9" stopOpacity="0" />
              </linearGradient>
            </defs>
            <CartesianGrid
              vertical={false}
              stroke="var(--line)"
              strokeDasharray="3 4"
            />
            <XAxis
              dataKey="name"
              axisLine={false}
              tickLine={false}
              fontSize={11}
              tickMargin={8}
              stroke="var(--muted)"
            />
            <YAxis
              axisLine={false}
              tickLine={false}
              fontSize={11}
              allowDecimals={false}
              stroke="var(--muted)"
            />
            <Tooltip
              contentStyle={{
                background: "var(--paper)",
                border: "1px solid var(--line)",
                borderRadius: 10,
              }}
            />
            <Area
              type="monotone"
              dataKey="Discovered"
              strokeWidth={2.5}
              stroke="#416af5"
              fill="url(#area)"
            />
            <Area
              type="monotone"
              dataKey="Applied"
              strokeWidth={2.5}
              stroke="#16b288"
              fill="transparent"
            />
          </AreaChart>
        </ResponsiveContainer>
        {!series.some((r) => r.Discovered || r.Applied) && (
          <div className="quiet">No activity in this period</div>
        )}
      </div>
    </div>
  );
}
export function Controls({ ctx, full = false }: any) {
  const { s, go, act, busy } = ctx,
    c = s.control,
    running = c.state === "Running",
    statusLabel = c.truthfulStatus || c.state,
    n = s.jobs.filter((x) => x.applied >= c.today).length,
    target = s.settings.limit;
  const cmd = (k) =>
    act(
      "control/" + k,
      {},
      k === "all"
        ? "Run requested"
        : k === "recover"
          ? "Recovery triggered"
          : "Automation updated",
    );
  const [consent, set] = useState("");
  return (
    <div className={"panel controls " + (full ? "formbox" : "")}>
      <div className="row between">
        <h3>Auto Apply</h3>
        <span
          className={
            "status " +
            (statusLabel === "Scheduled" || statusLabel === "Processing"
              ? "active"
              : "")
          }
        >
          <i />
          {statusLabel}
        </span>
      </div>
      <div className="row between mt-6">
        <span>Daily target</span>
        <b>
          {n} / {target}
        </b>
      </div>
      <progress className="my-3" value={n} max={target} />
      <div className="row split">
        <Clock3 />
        Next run{" "}
        <b>{c.next ? fmt(c.next.time, s.settings.zone) : "Not scheduled"}</b>
      </div>
      <div className="row split">
        <CheckCircle2 />
        Last run <b>{c.last ? fmt(c.last, s.settings.zone) : "No runs yet"}</b>
      </div>
      {!full ? (
        <B className="w-full mt-4" variant="outline" onClick={() => go("auto")}>
          Manage automation
          <ArrowRight />
        </B>
      ) : (
        <>
          <div className="row split">
            <Radio />
            Worker
            <b>
              {c.workerOnline
                ? `Online · ${fmt(c.heartbeat, s.settings.zone)}`
                : c.cronOnline
                  ? `Cron active · Worker idle`
                  : "Offline (no recent heartbeat)"}
            </b>
          </div>
          <div className="row split">
            <Clock3 />
            Last trigger
            <b>
              {c.lastTrigger
                ? fmt(c.lastTrigger, s.settings.zone)
                : "No triggers yet"}
            </b>
          </div>
          <div className="row split">
            <ShieldCheck />
            Services
            <b>
              API: Online · DB: {c.dbHealthy === false ? "Error" : "Connected"}{" "}
              · Gmail:{" "}
              {s.gmail
                ? `Ready (${c.gmailEmail || "owner"})`
                : "Disconnected"}
            </b>
          </div>
          <div className="row split">
            <Activity />
            Tasks
            <b>
              {c.pending ?? 0} pending · {c.completedTasks ?? 0} completed ·{" "}
              {c.failedTasks ?? 0} failed · {c.stuckTasks ?? 0} stuck
            </b>
          </div>
          {c.dailySummary && (
            <div className="row split">
              <CalendarDays />
              Today
              <b>
                {c.dailySummary.discovered} discovered ·{" "}
                {c.dailySummary.eligible} eligible · {c.dailySummary.applied}{" "}
                applied · {c.dailySummary.failed} failed
              </b>
            </div>
          )}
          <div className="row split">
            <Timer />
            Current job
            <b>
              {s.jobs.find((x) => x.status === "Processing")?.title || "Idle"}
            </b>
          </div>
          {c.whyStopped && <div className="info mt-2">{c.whyStopped}</div>}
          {c.whyRunDisabled && (
            <div className="info mt-2">{c.whyRunDisabled}</div>
          )}
          {c.lastError && (
            <div className="info mt-2">
              Last error: {c.lastError} — Use Recover &amp; retry or check
              Integrations.
            </div>
          )}
          <p>
            {
              s.jobs.filter(
                (x) => x.match.eligible && !x.applied && x.status !== "Skipped",
              ).length
            }{" "}
            eligible · {s.jobs.filter((x) => x.status === "Failed").length}{" "}
            failed · {c.pending} queued/active tasks · Success rate:{" "}
            {s.jobs.filter((x) => x.applied).length
              ? Math.round(
                  (s.jobs.filter((x) => x.applied).length * 100) /
                    Math.max(
                      1,
                      s.jobs.filter(
                        (x) => x.applied || x.status === "Failed",
                      ).length,
                    ),
                ) + "%"
              : "—"}
          </p>
          <div className="row my-5">
            <B disabled={busy || (c.running ?? 0) > 0} onClick={() => cmd("all")}>
              <Play />
              Run now
            </B>
            <B variant="outline" disabled={busy} onClick={() => cmd("recover")}>
              Recover &amp; retry
            </B>
            <B
              variant="outline"
              disabled={busy}
              onClick={() =>
                act("jobs/reevaluate", {}, "Existing jobs re-evaluated")
              }
            >
              Re-evaluate jobs
            </B>
            {running ? (
              <B variant="outline" onClick={() => cmd("pause")}>
                <Pause />
                Pause
              </B>
            ) : (
              <B variant="outline" onClick={() => cmd("sandbox")}>
                Start sandbox schedule
              </B>
            )}
            <B variant="danger" onClick={() => cmd("stop")}>
              <OctagonX />
              Emergency stop
            </B>
            <B variant="ghost" onClick={() => go("settings")}>
              Edit schedule
            </B>
          </div>
          <p>
            Pause and stop revoke authorization. Already transmitted requests
            cannot be recalled.
          </p>
          {c.sandbox ? (
            <div className="subbox">
              <h3>Live authorization</h3>
              <p>
                Authorized actions can deliver via Gmail to verified recruitment
                addresses or approved employer integrations.
              </p>
              {Array.isArray(c.liveChecklist) && (
                <div className="facts my-3">
                  {c.liveChecklist.map((item: any) => (
                    <div key={item.label}>
                      <small>{item.label}</small>
                      <strong>{item.ok ? "Ready" : "Missing"}</strong>
                    </div>
                  ))}
                </div>
              )}
              {!s.verified ? (
                <B onClick={() => go("profile")}>Confirm profile</B>
              ) : !c.live ? (
                <p>
                  Live delivery is disabled on this server (ENABLE_LIVE=false).
                  Sandbox discovery and matching remain active.
                </p>
              ) : (
                <>
                  <p>
                    {s.settings.mode} mode · up to {target} applications per day
                    · {s.preferences.threshold}% minimum. Discovery{" "}
                    {s.settings.discoverEnabled !== false ? "on" : "off"} ·
                    Matching {s.settings.matchEnabled !== false ? "on" : "off"}{" "}
                    · Email {s.settings.email ? "on" : "off"} · Follow-ups{" "}
                    {s.settings.followups ? "on" : "off"} · Daily report{" "}
                    {s.settings.reportEmail ? "on" : "off"}.
                  </p>
                  <Field
                    label="Type AUTHORIZE to enable live automation with these settings"
                    value={consent}
                    onChange={set}
                  />
                  <B
                    className="mt-3"
                    disabled={busy || consent !== "AUTHORIZE"}
                    onClick={() =>
                      act(
                        "control/live",
                        { consent, generation: c.generation },
                        "Live automation enabled",
                      )
                    }
                  >
                    Enable Live Mode
                  </B>
                </>
              )}
            </div>
          ) : (
            <div className="info row between">
              <span>Live authorization active · {s.settings.mode} mode</span>
              <B variant="outline" disabled={busy} onClick={() => cmd("revoke")}>
                Revoke authorization
              </B>
            </div>
          )}
          {Array.isArray(c.tasks) && c.tasks.length > 0 && (
            <details className="subbox mt-4" open>
              <summary>Task queue ({c.tasks.length} recent)</summary>
              {c.tasks.slice(0, 8).map((t: any) => (
                <div key={t.id} className="listItem">
                  <div>
                    <strong>
                      #{t.id} · {t.name} · {t.state}
                    </strong>
                    <p>
                      Attempts: {t.attempts}
                      {t.error ? ` · ${t.error}` : ""}
                    </p>
                  </div>
                  <small>
                    {fmt(t.ended || t.started || t.created, s.settings.zone)}
                  </small>
                </div>
              ))}
            </details>
          )}
          {Array.isArray(c.rejectionReasons) &&
            c.rejectionReasons.length > 0 && (
              <details className="subbox mt-4">
                <summary>Why jobs were rejected / held</summary>
                {c.rejectionReasons.map((r: any) => (
                  <div key={r.reason} className="listItem">
                    <span>{r.reason}</span>
                    <strong>{r.count}</strong>
                  </div>
                ))}
              </details>
            )}
          {Array.isArray(c.sourceStats) && c.sourceStats.length > 0 && (
            <details className="subbox mt-4">
              <summary>Source-wise discovery stats</summary>
              {c.sourceStats.map((st: any) => (
                <div key={st.name} className="listItem">
                  <div>
                    <strong>{st.name}</strong>
                    <p>{st.status || "—"}</p>
                  </div>
                  <small>
                    {st.discovered} found · {st.eligible} eligible ·{" "}
                    {st.applied} applied
                  </small>
                </div>
              ))}
            </details>
          )}
        </>
      )}
    </div>
  );
}
export function Overview({ ctx }: any) {
  const { s, go, open } = ctx;
  return (
    <div className="stack">
      {!s.verified && (
        <section className="hero">
          <Flight />
          <div>
            <small>GET STARTED</small>
            <h2>Set up your job hunt</h2>
            <p>
              Upload your resume and confirm your preferences to get
              personalized matches.
            </p>
            <B onClick={() => go("profile")}>
              <CloudUpload />
              {s.resume ? "Continue setup" : "Upload resume"}
              <ArrowRight />
            </B>
          </div>
        </section>
      )}
      {s.verified && !s.sources.some((x) => x.config) && (
        <div className="panel row between p-5">
          <b>Add a job feed to start daily discovery.</b>
          <B onClick={() => go("integrations")}>
            Choose sources
            <ArrowRight />
          </B>
        </div>
      )}
      <Metrics ctx={ctx} />
      <div className="duo">
        <Trend ctx={ctx} />
        <Controls ctx={ctx} />
      </div>
      <div className="panel lower">
        <div className="row between">
          <h3>Recent jobs</h3>
          <B size="sm" variant="ghost" onClick={() => go("discover")}>
            View all <ChevronRight />
          </B>
        </div>
        {s.jobs.length ? (
          s.jobs.slice(0, 4).map((x) => (
            <button key={x.id} onClick={() => open(x.id)} className="listItem">
              <div>
                <b>{x.title}</b>
                <p>
                  {x.company} · {x.location}
                </p>
              </div>
              <Badge>{x.status}</Badge>
            </button>
          ))
        ) : (
          <div className="row py-5">
            <BriefcaseBusiness size={18} />
            Your latest discoveries will appear here.
          </div>
        )}
      </div>
      <details className="panel lower">
        <summary>All-time performance</summary>
        <Metrics ctx={ctx} all="extra" />
      </details>
    </div>
  );
}
export function Analytics({ ctx }: any) {
  const { s } = ctx,
    [range, set] = useState(1),
    [data, update] = useState({});
  useEffect(() => {
    api("report/" + range)
      .then(update)
      .catch((e) => ctx.toast(e.message));
  }, [range, s]);
  const jobs = s.jobs,
    sent = jobs.filter((x) => x.applied);
  const groups = [
    ["Applications by platform", sent.map((x) => x.source)],
    ["Applications by role", sent.map((x) => x.title)],
    ["Status distribution", jobs.map((x) => x.status)],
    ["Match distribution", jobs.map((x) => x.match.label)],
    [
      "Salary · annual INR",
      jobs
        .filter((x) => x.amount != null && ["INR/year", "LPA"].includes(x.unit))
        .map((x) => {
          let n = x.unit === "LPA" ? x.amount : x.amount / 100000;
          return n < 3 ? "Under 3L" : n < 5 ? "3–5L" : n < 8 ? "5–8L" : "8L+";
        }),
    ],
    [
      "Most requested skills",
      jobs.flatMap((x) => x.match.matched.concat(x.match.missing)),
    ],
    ["Missing skills", jobs.flatMap((x) => x.match.missing)],
    [
      "Weekly submissions",
      sent.map(
        (x) =>
          "Week " +
          (1 + Math.floor((s.control.today - x.applied + 86400) / 604800)) +
          " back",
      ),
    ],
  ];
  return (
    <div className="stack">
      <Metrics all ctx={ctx} />
      <Trend ctx={ctx} />
      <section className="panel formbox">
        <div className="row between">
          <h2>Performance report</h2>
          <select
            aria-label="Report period"
            value={range}
            onChange={(e) => set(+e.target.value)}
          >
            <option value={1}>Today</option>
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
          </select>
        </div>
        <div className="facts">
          {Object.keys(data).map((k) => (
            <div key={k}>
              <small>{k}</small>
              {String(data[k]).startsWith("http") ? (
                <a className="link" href={data[k]}>
                  Open
                </a>
              ) : (
                <strong>{data[k] ?? "—"}</strong>
              )}
            </div>
          ))}
        </div>
      </section>
      <div className="fields">
        {groups.map(([title, list]) => (
          <div className="panel lower" key={title}>
            <h3>{title}</h3>
            {!list.length ? (
              <p>No records yet</p>
            ) : (
              <div className="chartarea">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart layout="vertical" data={bucket(list).slice(0, 6)}>
                    <XAxis type="number" allowDecimals={false} hide />
                    <YAxis
                      type="category"
                      dataKey="name"
                      width={120}
                      fontSize={11}
                    />
                    <Bar dataKey="value" fill="#4268ed" radius={[0, 4, 4, 0]} />
                    <Tooltip contentStyle={{ color: "#131f3a" }} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
