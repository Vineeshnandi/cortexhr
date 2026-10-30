# CortexHR anomaly API (Task 8)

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
