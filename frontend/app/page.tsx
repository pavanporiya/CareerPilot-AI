"use client";
import React, { useState, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  LayoutDashboard,
  Search,
  ScanSearch,
  Send,
  BriefcaseBusiness,
  CircleAlert,
  Files,
  FilePenLine,
  MessageSquareText,
  Inbox,
  CalendarDays,
  History,
  ChartColumn,
  ScrollText,
  Plug,
  UserRound,
  Settings,
  PanelLeft,
  Bell,
  Moon,
  Sun,
  Play,
  Plus,
  ChevronRight,
  FlaskConical,
  LogOut,
  ArrowUpRight,
  Download,
  Menu,
  X,
  OctagonX,
  ShieldCheck,
} from "lucide-react";
import { Button as B } from "../components/ui/button";
import { Overview, Controls, Analytics } from "./dashboard";
import { Wizard, AnswerBank, Integrations, Field } from "./setup";
import { Tracker, Import, Job, Modal, Empty } from "./jobs";
import { api, Data, fmt, attention } from "./lib";
const nav: any[] = [
  ["dashboard", "Dashboard", LayoutDashboard, "Workspace"],
  ["discover", "Discover Jobs", Search],
  ["matches", "AI Job Matches", ScanSearch],
  ["auto", "Auto Apply", Send],
  ["applications", "Applications", BriefcaseBusiness],
  ["attention", "Needs Attention", CircleAlert],
  ["resumes", "Resume Manager", Files, "Documents"],
  ["letters", "Cover Letters", FilePenLine],
  ["answers", "Answer Bank", MessageSquareText],
  ["inbox", "Email Inbox", Inbox, "Communication"],
  ["interviews", "Interviews", CalendarDays],
  ["follow", "Follow-ups", History],
  ["analytics", "Analytics", ChartColumn, "Insights"],
  ["logs", "Activity Logs", ScrollText],
  ["integrations", "Integrations", Plug, "Account"],
  ["profile", "Profile", UserRound],
  ["settings", "Settings", Settings],
];
function Logo() {
  return (
    <div className="logo">
      <i>
        <Send size={21} strokeWidth={2.4} />
      </i>
      <strong>CareerPilot</strong>
      <span>AI</span>
    </div>
  );
}
function Library({ ctx }: any) {
  const { s, page, open, go, act } = ctx;
  const items = {
    inbox: s.mail,
    interviews: s.interviews,
    follow: s.followups,
    logs: s.logs,
    resumes: s.resumes,
    letters: s.docs.filter((x) => x.letter),
  }[page];
  return (
    <div className="stack">
      {["inbox", "follow", "interviews"].includes(page) && !s.gmail && (
        <div className="panel lower row between">
          <b>Gmail is disconnected</b>
          <B variant="outline" onClick={() => go("integrations")}>
            View integrations
          </B>
        </div>
      )}
      {page === "resumes" && (
        <div className="panel lower row between">
          <b>{s.resumes.length} saved versions</b>
          <B onClick={() => go("profile")}>
            <Plus />
            Upload resume
          </B>
        </div>
      )}
      <div className="panel lower">
        {!items.length ? (
          <Empty title="No records yet">
            <p>
              {
                {
                  inbox:
                    "Replies to applications sent from this workspace will appear here.",
                  letters: "Prepare an application to create its letter.",
                  logs: "New activity will appear here.",
                  interviews: "Interview invitations will appear here.",
                  follow: "Scheduled follow-ups will appear here.",
                  resumes: "Upload a PDF or DOCX to get started.",
                }[page]
              }
            </p>
          </Empty>
        ) : (
          items.map((x, i) => {
            const r = s.jobs.find((j) => j.id === x.id);
            if (page === "resumes")
              return (
                <div key={i} className="listItem">
                  <strong>
                    {x.name} {s.resume === x.id ? "· Active" : ""}
                  </strong>
                  <a className="link" href={"/api/resumes/" + x.id}>
                    <Download size={16} />
                    Original
                  </a>
                </div>
              );
            if (page === "logs")
              return (
                <div key={i} className="listItem">
                  <div>
                    {x.text}{" "}
                    {r && (
                      <button className="link" onClick={() => open(x.id)}>
                        {r.company} #{x.id}
                      </button>
                    )}
                  </div>
                  <small>{fmt(x.time, s.settings.zone)}</small>
                </div>
              );
            return (
              <section key={i} className="listItem">
                <div>
                  <strong>
                    {r?.company} · {r?.title}
                  </strong>
                  <p>
                    {x.category || x.status}{" "}
                    {x.due
                      ? "#" + x.number + " · " + fmt(x.due, s.settings.zone)
                      : x.letter?.slice(0, 135) || x.subject}
                  </p>
                  {x.snippet && (
                    <>
                      <p>
                        {x.sender} · {x.snippet}
                      </p>
                      <b>
                        {x.date} {x.time} {x.deadline}
                      </b>
                      {x.link && (
                        <a
                          className="link"
                          href={x.link}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Meeting link
                        </a>
                      )}
                    </>
                  )}
                </div>
                <B variant="outline" onClick={() => open(x.id)}>
                  View
                </B>
              </section>
            );
          })
        )}
      </div>
      {page === "resumes" && s.docs.length > 0 && (
        <section className="panel lower">
          <h3>Tailored resumes</h3>
          {s.docs.map((d) => (
            <button key={d.id} className="listItem" onClick={() => open(d.id)}>
              #{d.id} · {s.jobs.find((j) => j.id === d.id)?.title}
              <ChevronRight />
            </button>
          ))}
        </section>
      )}
    </div>
  );
}
export default function Home() {
  const [s, update] = useState<Data | null>(null),
    [auth, login] = useState<Data | null>(null),
    [page, route] = useState("dashboard"),
    [mini, collapse] = useState(false),
    [drawer, show] = useState(false),
    [dark, theme] = useState(false),
    [dialog, modal] = useState<any>(null),
    [msg, toast] = useState(""),
    [busy, working] = useState(false),
    [access, key] = useState(""),
    [fail, failure] = useState(""),
    [del, confirmDel] = useState("");
  const refresh = useCallback(async () => {
    const next = await api("state");
    update(next);
    return next;
  }, []);
  const go = (k) => {
    location.hash = k;
    route(k);
    show(false);
    modal(null);
    window.scrollTo(0, 0);
  };
  const act = async (path, data = {}, ok = "") => {
    working(true);
    try {
      const r = await api(path, data);
      if (["logout", "delete"].includes(path)) {
        location.href = "/";
        return r;
      }
      await refresh();
      if (ok) toast(ok);
      return r;
    } catch (e: any) {
      toast(e.message);
      if (e.message === "Sign in again") location.reload();
    } finally {
      working(false);
    }
  };
  useEffect(() => {
    const read = () => {
      const k = location.hash.slice(1);
      route(nav.find((n) => n[0] === k) ? k : "dashboard");
    };
    theme(localStorage.getItem("theme") === "dark");
    async function start() {
      try {
        const hash = location.hash.slice(1);
        if (hash.startsWith("access=")) {
          history.replaceState(null, "", "/");
          await api("login", { key: hash.slice(7) });
        }
        read();
        const info = await api("auth");
        login(info);
        if (info.signed) await refresh();
        if (location.search.includes("error=oauth"))
          toast(
            "Google connection failed. Check your owner account and callback URL.",
          );
      } catch (e: any) {
        failure(e.message);
      }
    }
    start();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, [refresh]);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);
  useEffect(() => {
    if (!msg) return;
    const id = setTimeout(() => toast(""), 4500);
    return () => clearTimeout(id);
  }, [msg]);
  useEffect(() => {
    if (!s) return;
    const timer = setInterval(
      async () => {
        try {
          const n = await api("state");
          if (n.settings.notify && n.notices.length > s.notices.length)
            toast(n.notices[0].text);
          update(n);
        } catch (e: any) {
          if (e.message === "Sign in again") location.reload();
        }
      },
      s.control.pending ? 3000 : 30000,
    );
    return () => clearInterval(timer);
  }, [s]);
  const popup = msg && (
    <div role="status" className="toast" onClick={() => toast("")}>
      {msg}
    </div>
  );
  if (!s)
    return (
      <div className="login">
        <div className="panel formbox">
          <Logo />
          {fail ? (
            <>
              <p>{fail}</p>
              <B onClick={() => location.reload()}>Retry</B>
            </>
          ) : auth && !auth.signed ? (
            <>
              <h2>Open your workspace</h2>
              {auth.local && (
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                      await api("login", { key: access });
                      key("");
                      await refresh();
                    } catch (e: any) {
                      toast(e.message);
                    }
                  }}
                >
                  <p>
                    Use your local launcher or enter the private key from
                    .local/LOCAL_KEY.
                  </p>
                  <Field
                    label="Access key"
                    type="password"
                    value={access}
                    onChange={key}
                  />
                  <B className="mt-4 w-full">Sign in</B>
                </form>
              )}
              {auth.google && (
                <B className="mt-3 w-full" asChild>
                  <a href="/api/oauth/login">Sign in with Google</a>
                </B>
              )}
            </>
          ) : (
            <div className="loader" />
          )}
        </div>
        {popup}
      </div>
    );
  const ctx = {
    s,
    page,
    go,
    act,
    busy,
    toast,
    close: () => modal(null),
    open: (id) => modal(id),
    add: () => modal("add"),
  };
  const title = nav.find((x) => x[0] === page)[1],
    user = s.profile.name.split(" "),
    count = s.jobs.filter(attention).length;
  return (
    <div
      className={"shell " + (mini ? "narrow " : "") + (drawer ? "mobile" : "")}
    >
      {drawer && (
        <button
          className="mask"
          onClick={() => show(false)}
          aria-label="Close sidebar"
        />
      )}
      <aside>
        <Logo />
        <nav>
          {nav.map(([k, t, Icon, group]) => (
            <React.Fragment key={k}>
              {group && <small>{group}</small>}
              <button
                title={t}
                onClick={() => go(k)}
                className={k === page ? "selected" : ""}
              >
                <Icon size={17} />
                <span>{t}</span>
                {k === "attention" && count > 0 && <em>{count}</em>}
              </button>
            </React.Fragment>
          ))}
        </nav>
        <div className="account">
          <button onClick={() => go("profile")} className="avatar">
            {user
              .map((n) => n[0])
              .join("")
              .slice(0, 2)}
          </button>
          <div>
            <b>{s.profile.name}</b>
            <small>{s.profile.level || "Personal account"}</small>
          </div>
          <B
            variant="ghost"
            size="icon"
            aria-label="Sign out"
            onClick={() => act("logout")}
          >
            <LogOut />
          </B>
        </div>
      </aside>
      <main>
        <header>
          <B
            variant="ghost"
            size="icon"
            aria-label="Toggle sidebar"
            onClick={() => (innerWidth <= 900 ? show(true) : collapse(!mini))}
          >
            <PanelLeft />
          </B>
          <div className="crumb">
            Workspace <ChevronRight size={14} />
          </div>
          <b>{title}</b>
          <div className="ml-auto row">
            <button
              className={"mode " + (s.control.sandbox ? "" : "live")}
              onClick={() => go("auto")}
            >
              <FlaskConical size={14} />
              {s.control.sandbox ? "Sandbox mode" : "Live mode"}
            </button>
            {!s.control.sandbox && (
              <B
                variant="danger"
                size="sm"
                onClick={() => act("control/stop", {}, "Stopped")}
              >
                <OctagonX />
                Stop
              </B>
            )}
            <B
              variant="ghost"
              size="icon"
              aria-label="Change theme"
              onClick={() => {
                theme(!dark);
                localStorage.setItem("theme", dark ? "light" : "dark");
              }}
            >
              {dark ? <Sun /> : <Moon />}
            </B>
            <B
              variant="ghost"
              size="icon"
              aria-label="Notifications"
              className="relative"
              onClick={() => modal("bell")}
            >
              <Bell />
              {s.notices.length > 0 && <i className="dot" />}
            </B>
          </div>
        </header>
        <div className="content">
          <div className="row between heading">
            <div>
              <h1>
                {page === "dashboard"
                  ? "Welcome back, " + user[0] + " 👋"
                  : title}
              </h1>
              {page === "dashboard" && (
                <p>
                  Today’s job hunt overview <span>·</span>{" "}
                  {new Date().toLocaleDateString("en-US", {
                    weekday: "long",
                    day: "numeric",
                    month: "short",
                    timeZone: s.settings.zone,
                  })}
                </p>
              )}
            </div>
            {[
              "dashboard",
              "discover",
              "applications",
              "matches",
              "attention",
            ].includes(page) && (
              <div className="row">
                <B variant="outline" onClick={ctx.add}>
                  <Plus />
                  Add job
                </B>
                <B
                  disabled={busy || (s.control.running ?? 0) > 0}
                  onClick={() =>
                    act(
                      "control/" + (page === "discover" ? "discover" : "all"),
                      {},
                      "Run requested",
                    )
                  }
                >
                  <Play fill="currentColor" size={14} />
                  {(s.control.running ?? 0) > 0 ? "Running…" : "Run now"}
                </B>
              </div>
            )}
            {page === "inbox" && s.gmail && (
              <B
                onClick={() =>
                  act("control/mail", {}, "Mailbox sync requested")
                }
              >
                Sync inbox
              </B>
            )}
          </div>
          <motion.div
            key={page}
            initial={{ opacity: 0.25, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.18 }}
          >
            {page === "dashboard" ? (
              <Overview ctx={ctx} />
            ) : page === "auto" ? (
              <Controls ctx={ctx} full />
            ) : page === "analytics" ? (
              <Analytics ctx={ctx} />
            ) : ["discover", "matches", "applications", "attention"].includes(
                page,
              ) ? (
              <Tracker ctx={ctx} />
            ) : page === "integrations" ? (
              <Integrations ctx={ctx} />
            ) : page === "answers" ? (
              <AnswerBank ctx={ctx} />
            ) : ["settings", "profile"].includes(page) ? (
              <div className="stack">
                <Wizard ctx={ctx} first={page === "settings" ? 5 : 0} />
                {page === "settings" && (
                  <div className="panel formbox">
                    <h3>Private data</h3>
                    <p>
                      The export includes resume files and private answers. Keep
                      it secure.
                    </p>
                    <div className="row mt-3">
                      <B asChild variant="outline">
                        <a href="/api/export/json">Export my data</a>
                      </B>
                      <B
                        variant="outline"
                        disabled={busy}
                        onClick={() =>
                          act("logout/all", {}, "All sessions revoked")
                        }
                      >
                        Revoke all sessions
                      </B>
                    </div>
                    <details>
                      <summary>Delete account and local data</summary>
                      <p>
                        Deletes the current workspace, history and consents.
                        This cannot be undone.
                      </p>
                      <Field
                        label="Type DELETE to confirm"
                        value={del}
                        onChange={confirmDel}
                      />
                      <B
                        className="mt-3"
                        variant="danger"
                        disabled={del !== "DELETE"}
                        onClick={() => act("delete", { confirm: del })}
                      >
                        Delete account
                      </B>
                    </details>
                  </div>
                )}
              </div>
            ) : (
              <Library ctx={ctx} />
            )}
          </motion.div>
        </div>
      </main>
      {dialog === "add" ? (
        <Import ctx={ctx} />
      ) : typeof dialog === "number" ? (
        <Job id={dialog} ctx={ctx} />
      ) : dialog === "bell" ? (
        <Modal title="Notifications" close={ctx.close}>
          {s.notices.length ? (
            <>
              <B variant="outline" onClick={() => act("control/read")}>
                Mark all read
              </B>
              {s.notices.map((n, i) => (
                <div className="listItem" key={i}>
                  {n.text}
                  <small>{fmt(n.time)}</small>
                </div>
              ))}
            </>
          ) : (
            <Empty title="No unread notifications" />
          )}
        </Modal>
      ) : null}
      {busy && <div className="busy" />}
      {popup}
    </div>
  );
}
