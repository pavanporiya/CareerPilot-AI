const { chromium } = require("playwright"),
  { spawn } = require("child_process"),
  { createInterface } = require("readline"),
  fs = require("fs"),
  path = require("path"),
  assert = require("node:assert/strict");
const py = spawn(
  process.env.TEST_PYTHON || "python",
  ["scripts/test_bridge.py"],
  { stdio: ["pipe", "pipe", "inherit"] },
);
const lines = createInterface({ input: py.stdout })[Symbol.asyncIterator]();
let browser,
  chain = Promise.resolve();
async function run() {
  const init = JSON.parse((await lines.next()).value);
  browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 970 },
  });
  page.setDefaultTimeout(12000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") console.log(m.text().slice(0, 220));
  });
  await page.route("**/*", async (route) => {
    const q = route.request(),
      u = new URL(q.url());
    if (u.hostname !== "pilot.test") return route.abort();
    if (u.pathname.startsWith("/api/")) {
      const exchange = async () => {
        const headers = await q.allHeaders();
        const body = q.postDataBuffer() || Buffer.alloc(0);
        headers["content-length"] = String(body.length);
        py.stdin.write(
          JSON.stringify({
            method: q.method(),
            path: u.pathname + u.search,
            headers,
            body: body.toString("base64"),
          }) + "\n",
        );
        const result = JSON.parse((await lines.next()).value);
        if (result.status >= 400)
          console.log(
            u.pathname,
            result.status,
            Buffer.from(result.body, "base64").toString().slice(0, 180),
          );
        return route.fulfill({
          ...result,
          body: Buffer.from(result.body, "base64"),
        });
      };
      return (chain = chain.then(exchange));
    }
    const file =
      u.pathname === "/"
        ? "server/app/index.html"
        : u.pathname.replace(/^\/_next\//, "");
    if (!file.startsWith("static/") && file !== "server/app/index.html")
      return route.abort();
    return route.fulfill({ path: path.resolve("frontend/.next", file) });
  });
  const button = (name) =>
    page.getByRole("button", { name, exact: true }).first().click();
  const field = (label, value) =>
    page.getByLabel(label, { exact: true }).first().fill(value);
  try {
    await page.goto("http://pilot.test/");
    await field("Access key", init.key);
    await button("Sign in");
    await page.getByText("Set up your job hunt").waitFor();
    const capture = async (name) => {
      if (process.env.SHOTS)
        await page.screenshot({
          path: path.join(process.env.SHOTS, name + ".png"),
        });
    };
    await page.waitForTimeout(500);
    await capture("desktop");
    await button("Upload resume");
    await page
      .locator("input[type=file]")
      .setInputFiles({
        name: "sample.pdf",
        mimeType: "application/pdf",
        buffer: Buffer.from(init.resume, "base64"),
      });
    await page.getByText("sample.pdf").waitFor();
    await button("Continue");
    assert.equal(
      await page.getByLabel("Full name", { exact: true }).inputValue(),
      "Example User",
    );
    await button("Continue");
    await button("Continue");
    await button("Continue");
    await button("Continue");
    await button("Confirm profile");
    await button("Add job");
    await field("Company", "Example Employer");
    await field("Job title", "Data Analyst");
    await field("Original HTTPS link", "https://career.example/jobs/1");
    await field(
      "Job description",
      "Seeking a fresher with Python and SQL skills.",
    );
    await field("Location", "Ahmedabad");
    await page
      .getByRole("dialog")
      .locator("select")
      .nth(0)
      .selectOption("Hybrid");
    await page
      .getByRole("dialog")
      .locator("select")
      .nth(1)
      .selectOption("Full-time");
    await field("Minimum years", "0");
    await field("Minimum listed pay", "500000");
    await field(
      "Posted (local time)",
      new Date(Date.now() - new Date().getTimezoneOffset() * 60000 - 60000)
        .toISOString()
        .slice(0, 16),
    );
    await button("Analyze job");
    await button("Prepare documents");
    await page.getByText(/estimated keyword alignment/).waitFor();
    await button("Close dialog");
    await button("Applications");
    await button("Kanban");
    await page.getByText("Data Analyst", { exact: true }).first().waitFor();
    await button("Dashboard");
    await page.setViewportSize({ width: 390, height: 850 });
    await page.waitForTimeout(600);
    await capture("mobile");
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await button("Toggle sidebar");
    await button("Settings");
    await page.getByText("Daily schedule", { exact: true }).waitFor();
    await page.setViewportSize({ width: 1320, height: 900 });
    for (const name of [
      "Analytics",
      "Auto Apply",
      "Integrations",
      "Answer Bank",
      "Needs Attention",
      "Email Inbox",
      "Follow-ups",
      "Activity Logs",
      "Cover Letters",
      "Interviews",
      "AI Job Matches",
      "Resume Manager",
      "Discover Jobs",
    ]) {
      await page.locator("nav").getByTitle(name, { exact: true }).click();
      await page.waitForTimeout(180);
      if (errors.length) throw Error(errors.join(","));
    }
    console.log(
      "PASS • Chromium, FastAPI, profile, PDF, matching, documents, Kanban, mobile and sidebar",
    );
  } catch (e) {
    console.log((await page.locator("body").innerText()).slice(-800), errors);
    throw e;
  }
}
run()
  .catch((e) => {
    console.error(e);
    process.exitCode = 1;
  })
  .finally(async () => {
    py.stdin.end();
    if (browser) await browser.close();
  });
