# CortexHR API (v1): attrition, anomaly, chatbot, resume ranking, pay bands, forecast

Two saved detectors served through FastAPI. Models load once, when the app starts.

## Run it
    cd 05_Starter/api_skeleton
    uvicorn app.main:app --port 8000
Open http://127.0.0.1:8000/docs for the interactive page.

## Test it (7 tests)
    python -m pytest tests -v

## Call it with curl
    curl.exe -s http://127.0.0.1:8000/v1/health
    curl.exe -s -X POST http://127.0.0.1:8000/v1/anomaly/attendance -H "Content-Type: application/json" --data "@examples/attendance_impossible.json"
    curl.exe -s -X POST http://127.0.0.1:8000/v1/anomaly/payroll -H "Content-Type: application/json" --data "@examples/payroll_negative_net.json"
    curl.exe -s -w "\nHTTP %{http_code}\n" -X POST http://127.0.0.1:8000/v1/anomaly/attendance -H "Content-Type: application/json" --data "@examples/attendance_bad_input.json"

Responses I got:

    {"status":"ok","service":"cortexhr"}
    {"anomaly_score":0.115,"flagged":true,"reason_code":"IMPOSSIBLE_HOURS","reason_text":"Present days (25) exceed scheduled days (20)","money_at_risk":null,"model_version":"anomaly-attendance-v1"}
    {"anomaly_score":0.786,"flagged":true,"reason_code":"NEGATIVE_NET_PAY","reason_text":"Deductions exceed gross pay","money_at_risk":30000.0,"model_version":"anomaly-payroll-v1"}
    {"detail":[{"type":"greater_than_equal","loc":["body","present_days"],"msg":"Input should be greater than or equal to 0","input":-1,"ctx":{"ge":0}}]}
    HTTP 422

## Endpoints
| Method and path | What it does |
|---|---|
| GET /v1/health | Service check |
| POST /v1/anomaly/attendance | One attendance row, returns the official 6 fields |
| POST /v1/anomaly/payroll | One payslip, returns the official 6 fields |
| POST /v1/anomaly/attendance/batch | 1 to 500 attendance rows in one call |
| POST /v1/anomaly/payroll/batch | 1 to 500 payslips in one call |

Bad input (a negative number, text instead of a number, a missing field, or a batch of 0 or more than 500 rows) returns 422 with the field name.

## Batch limits (my choice)
At most 500 rows per call, so one request stays fast and cannot tie up the service. At least 1 row.

## Model versions
anomaly-attendance-v1 and anomaly-payroll-v1. Every result carries its model_version, so it can be traced to the exact model.

## Known limits
- The API does not receive unpaid-absence fields, so LONG_UNPAID_ABSENCE is not possible here. The attendance model is trained on the 7 fields the API receives plus attendance_rate.
- DUPLICATE_PAYMENT and FIXED_PAY_ABOVE_ROLE need other rows, so a single payslip cannot show them.
- When a rule flags a row, anomaly_score can be low (the model does not find it unusual), so score and flag can disagree.
- Money at risk is my estimate from the payslip columns, not an exact amount.
- Only load .joblib files you made yourself: loading one can run code.

## Chat endpoint (Task 9)
    curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" --data "@examples/chat_faq.json"
    curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" --data "@examples/chat_personal.json"
    curl.exe -s -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" --data "@examples/chat_unsure.json"
    curl.exe -s -w "\nHTTP %{http_code}\n" -X POST http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" --data "@examples/chat_bad_input.json"

The bot (chat-intent-v1) cleans the text, matches near-identical FAQ questions directly, otherwise classifies the intent with TF-IDF and logistic regression, and answers only when confidence is at least 0.7. Below that it says it is not sure and gives the HR contact. Personal questions (leave balance, manager) are not answered until Task 10 adds names, dates and permissions.

Limits: test accuracy 0.795 on the first version; many natural-wording questions get "not sure"; chitchat and out_of_scope can be mixed up. The message is limited to 500 characters.

## Endpoints (all under /v1)
| Method and path | What it does | Model version |
|---|---|---|
| GET /v1/health | Service check, with the version of every model | n/a |
| POST /v1/anomaly/attendance, /payroll | One row, returns the official 6 fields | anomaly-attendance-v1, anomaly-payroll-v1 |
| POST /v1/anomaly/attendance/batch, /payroll/batch | 1 to 500 rows in one call | same |
| POST /v1/chat | Chatbot reply (Task 9 bot: intents, FAQs, refuses other people's pay) | chat-intent-v1 |
| GET /v1/attrition/risk/{employee_id} | Stored attrition-v2 report: score, band, 3 reasons, human-review note | attrition-v2 |
| POST /v1/attrition/score | Live attrition-v2 score and band from employee features (no reasons) | attrition-v2 |
| POST /v1/resume/rank | Rank resumes for a job (never uses name, gender, age or college tier) | rank-v1 |
| POST /v1/paybands/recommend | Low, mid and high pay band for a role (a range, never one number) | paybands-v1 |
| GET /v1/forecast/headcount | Saved 6-month forecast with an 80% interval | headcount-sarimax-events-v1 |

Bad input returns 422, an unknown ID returns 404, and a missing or wrong API key returns 401 (health is always open).

## Settings (environment variables, never in the repository)
| Name | What it does |
|---|---|
| CORTEXHR_API_KEY | If set, every call except /v1/health must send it in the X-API-Key header |
| LOG_LEVEL | INFO by default |
| MODEL_DIR, DATA_DIR | Optional: where the models and data files are (default: next to the app) |
| PYTHON_VERSION | Set on the host: 3.14.7, the same Python the models were saved with |

See .env.example for the names. A real .env file is ignored by git.

## Hosting options (checked November 2026)
| Host | Memory (free) | Sleep behaviour | Build limit | Price |
|---|---|---|---|---|
| Render | 512 MB, 0.1 CPU | Sleeps after 15 min idle, about 1 min to wake | 500 build minutes a month | Free; $7 a month with no sleep |
| Google Cloud Run | Set per service | Scales to zero, cold start 2 to 5 s | Needs a Dockerfile | Free allowance; needs a card; about $15 to $20 a month to keep one instance warm |
| Hugging Face Spaces | 16 GB | Free hardware suspended after about 2 days | n/a | Docker Spaces need a paid plan |
| Railway | 0.5 GB | Always on | n/a | $5 trial credit for 30 days, then about $1 of credit a month |
| Fly.io | 256 MB | Always on | n/a | No free allowance; 2-hour trial |

**My choice: Render free.** The whole app uses 199 MB with every model loaded (512 MB available), the free plan supports my Python version (3.14.7), it needs no card, and it deploys from GitHub. The cost is a wake-up of about one minute after 15 idle minutes. If real users relied on it, I would pay the $7 plan.

## Smoke test
    python smoke_test.py http://127.0.0.1:8000        (local)
    python smoke_test.py https://YOUR-LIVE-ADDRESS    (live; set CORTEXHR_API_KEY first)

It calls /v1/health and one real prediction for each model, and exits with an error if any check fails.

## Live address
https://<your-address>.onrender.com   (health: /v1/health, docs: /docs; calls need the X-API-Key header)

## Load test (Render free plan)
100 simultaneous requests to /v1/paybands/recommend: all 200; median 6.9 s, slowest 7.1 s, about 14 requests a second. With 20 requests: median 2.0 s. Nothing failed; waiting time grew. Script: loadtest.py.
