# Integration capabilities

| Provider | Discovery | Submission | Configuration |
| --- | --- | --- | --- |
| Remotive | Search the public feed, up to 100 listings | Manual | Enable it. Results display the source and link. Six-hour cooldown |
| Greenhouse, Lever, Ashby, SmartRecruiters | Employer-specific public boards | Manual | Enter one or more public board slugs, up to ten per adapter |
| Adzuna India | API search | Manual | ADZUNA_ID and ADZUNA_KEY |
| JSearch | API search | Manual | JSEARCH_KEY with RapidAPI subscription |
| Employer | Administrator-approved JSON feed | Only explicitly permitted browser or email channels | EMPLOYERS_JSON and in-app authorization |
| LinkedIn Jobs, Naukri, Indeed, Internshala, Foundit, Shine, Apna, Hirist, Cutshort, Unstop, Freshersworld | User imports a job link and description | Manual | Sign in on the original site if required |
| Wellfound, Glassdoor, Remote OK, We Work Remotely, Himalayas, Jobicy, Y Combinator Jobs | User import | Manual | No scraping, login collection or platform session reuse |
| Workday, BambooHR, Zoho Recruit, Freshteam, other websites | User import | Manual | No standard write integration configured |
| Google | Owner login with verified Google email | Gmail messages if authorized | OAuth web client, Gmail API and exact owner email |
| OpenAI, Gemini, Ollama | Optional extraction and semantic ranking | No submission authority | Server-side credentials and model configuration |

The API feeds use a bounded page or employer listing response. Search adapters use the first primary role. They do not exhaust every possible result. Refresh intervals are enforced per source, with at most two scheduled discovery passes daily. A failed, throttled or invalid feed is logged. Check the last run and error under Integrations. Incomplete listings, missing original publication dates and non-specific salary ranges normally need review.

## Google and Gmail

1. Create a Google Cloud project, enable Gmail API and configure an OAuth web client. Add your owner email as a test user when required. Register the exact redirect URL `http://127.0.0.1:3000/api/oauth/callback` for local use or `https://YOUR-DOMAIN/api/oauth/callback` for a hosted server.
2. Copy .env.example to .env. Set OWNER_EMAIL, GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET. Restart the service. Login uses openid and email. Gmail requests offline access to gmail.readonly and gmail.send. Refresh tokens are encrypted in the database. Disconnect sends a Google revocation request.
3. Connect Google Mail from Integrations. Use **Sync inbox** to refresh Gmail threads previously sent by this application. The reader uses subject lines, sender information and snippets. It extracts candidate dates, meeting links and instructions when recognizable. It does not scan unrelated mail, parse general job-alert newsletters or reliably match replies in new threads, including some bounces. Check Gmail independently before following up.
4. Follow-ups default to 7 and 14 weekdays, ignoring public holidays. They are available for authorized Gmail applications only. The engine rechecks the thread and vacancy. A detected reply, decline, manual status change, opt-out recorded through **Stop follow-ups**, closure or authorization revocation stops pending follow-ups. The automatic calendar never confirms interviews or accepts an offer.

## AI

Local mode uses rules with no AI network traffic. Choose AI_PROVIDER as openai, gemini or ollama to request embeddings. Provide OPENAI_API_KEY or GEMINI_API_KEY on the server, or OLLAMA_URL for a private Ollama instance with an installed embedding model. Set EMBED_MODEL if needed. The defaults are text-embedding-3-small, gemini-embedding-2 and nomic-embed-text. Optional embeddings send job text, skill names and up to twelve project summaries to that provider for ranking.

Set AI_PARSE_RESUME=true and PARSE_MODEL to an available text model only if you authorize sending up to 16,000 characters of resume text to that provider. Only exact fragments of the resume are accepted as suggestions. Review them for context. A provider outage falls back to rules. The provider cannot write answers to the bank, change filters or send messages. Never enter keys in the browser.

## Authorized employer connector

Use only a domain under employer control with explicit integration permission. Replace every illustrative value below. Do not enable an example host. The server consumes a single-line JSON object in EMPLOYERS_JSON. Each key is the exact employer host. The feed and application URL must be HTTPS on that host. Do not point the service at internal admin endpoints.

```json
{
  "careers.example.org": {
    "company": "Example",
    "feed": "https://careers.example.org/openings.json",
    "permission": true,
    "acceptsEmail": false,
    "path": "/apply/",
    "steps": [
      {
        "fields": {"full_name": "Full name", "email": "Email", "cv": "Resume"},
        "labels": {"full_name": "Full name", "email": "Email address", "cv": "Upload resume"}
      }
    ],
    "submit": "button[type=submit]",
    "submitPath": "/applications",
    "proof": "[data-receipt]",
    "proofRegex": "RECEIPT-[0-9]+"
  }
}
```

The feed must return a JSON object with a jobs array matching the Listing schema in docs/openapi.json. Required fields are company, title, description and url. Supply reliable published and deadline timestamps with timezone offsets, plus location, mode, type, years, amount, unit, requisition, degree, graduation, requirements, authorization, questions and letterRequired when relevant. job.company must exactly match the configured company. Keep the record unchanged through submission. The worker checks it again before sending. Removing the listing stops future automated contact. Email requires acceptsEmail, the application instruction and exactly one matching published address or an explicit email field. Gmail sends the prepared PDF and a letter when required. Configuring only email requires no browser fields.

For forms, provision Chromium with `python -m playwright install chromium`. Each step maps visible HTML names to known facts or approved questions. Configure the exact displayed label where it differs. Repeated fields use their individual names and separately approved answers. A next selector may advance a client-side page. Dynamic, conditional and repeating sections need employer-specific mappings. This adapter blocks cross-origin network access and intermediate POST requests. Only a single same-host final POST to submitPath is permitted. A successful response and a receipt matching proofRegex are both required. CAPTCHA, OTP, sensitive declarations, tests, login, changed labels, additional unmapped controls and unsupported custom widgets require human action. No account security bypass is implemented.

Run the local test suite. Validate each adapter on a permissioned test tenant with synthetic profiles and independent confirmation before considering live use. Sandbox Mode never visits a real form or transmits a submission. It stops at document preparation, question mapping and review. Integration tests exercise the field adapter with controlled elements. Do not treat a mock receipt as proof of a real application.

To turn on live processing, configure approved employers and ENABLE_LIVE=true, select the Employer source, save, connect Gmail when needed, confirm the profile and review the settings. Use **Auto Apply** and type **AUTHORIZE**. A changed employer configuration invalidates live permission. Pause or stop immediately prevents new submissions at the next guard. An in-flight network request can still complete. An uncertain outcome is held for external verification.

## Provider references

[Google web OAuth](https://developers.google.com/identity/protocols/oauth2/web-server) · [Gmail sending](https://developers.google.com/workspace/gmail/api/guides/sending) · [Remotive](https://remotive.com/remote-jobs/api) · [Greenhouse](https://developers.greenhouse.io/job-board.html) · [Lever](https://github.com/lever/postings-api) · [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) · [Adzuna](https://developer.adzuna.com/docs/search) · [OpenAI embeddings](https://developers.openai.com/api/docs/guides/embeddings) · [Gemini embeddings](https://ai.google.dev/gemini-api/docs/embeddings) · [Ollama](https://docs.ollama.com/api/embed)
