# API reference

All endpoints are under /api. Browser requests use the HttpOnly pilot cookie. Every POST needs the configured Origin, X-CareerPilot header set to 1 and a Content-Length. Send JSON unless uploading a file. Use an empty JSON object for action endpoints without fields. Sessions expire after 12 hours. Unauthorized requests return 401, invalid input 400 or 422, duplicates 409 and request limits 429. The interactive OpenAPI viewer is available locally after login at /api/docs. See [generated schema](openapi.json).

| Method | Path | Operation |
| --- | --- | --- |
| GET | /health, /auth | Server check and sign-in capabilities |
| POST | /login, /logout | Local key in key property, or clear session |
| GET | /oauth/login, /oauth/gmail, /oauth/callback | Google redirect and one-time cookie-bound state |
| POST | /disconnect | Revoke Gmail grant and clear live authorization |
| GET | /state | Profile, setup, queue, states, job summaries, logs, notifications and saved document index |
| POST | /resumes | Multipart field file, up to 6 MB. Returns id, name, suggestions and extracted text |
| GET | /resumes/{id} | Original file |
| POST | /setup | profile, preferences, settings, resume ID and verified flag. Use the initial /state as the template |
| POST | /answer | question and approved answer. An empty answer removes an entry |
| POST | /sources | A map of provider names to booleans or board slugs. Replaces the saved selection |
| POST | /jobs | Import one Listing. No remote fetch or live submission |
| GET | /jobs/{id} | Application description, channel, files, answers, receipt and timeline |
| POST | /jobs/{id}/{action} | prepare, approve, retry, notes, close, skip, status or confirm |
| GET | /file/{id}/{format} | PDF, DOCX, TXT letter or JSON comparison using lowercase extensions |
| POST | /control/{action} | sandbox, live, pause, stop, all, discover, mail, report or read |
| GET | /report/{days} | Rolling 1, 7 or 30 day report |
| GET | /export/{format} | csv, xlsx or full private json. Optional comma-separated ids for tracker files |
| POST | /delete | Requires confirm equal to DELETE. Clears owner data and creates an empty workspace with template defaults |

The ID returned from /jobs and the job rows in /state is the application ID. The notes action accepts text. The status action accepts one of the response stages exposed by /state and requires an existing receipt. Confirm requires proof supplied by the owner. Every owner-reported receipt is labeled as such. The live control requires the current generation and consent phrase from the in-app authorization page. Keep it out of scripts and logs.

Example for a manual import. Set published to the real date when known and use only an actual listing for job search.

```json
{
  "company": "Example",
  "title": "Data Analyst",
  "description": "Full-time analyst opening. Python and SQL. Freshers may apply.",
  "location": "Ahmedabad",
  "mode": "Hybrid",
  "type": "Full-time",
  "url": "https://careers.example.org/apply/123",
  "amount": 5,
  "unit": "LPA",
  "years": 0,
  "questions": ["What is your notice period?"]
}
```

The example lacks a posting date and must remain in review. The app never fetches a pasted link. For monetary fields, INR/year, LPA and INR/month can be converted exactly apart from rounding to two decimal places. USD and hourly offers need separate verified values. A range never becomes a scalar automatically.
