# Release notes

## v1.0.0 (2026-11-20)

### Included
- 7 models behind one live API: attendance anomaly, payroll anomaly, HR chatbot, attrition risk, pay bands, resume ranking, headcount and attrition forecast
- Endpoints: /v1/health, /v1/anomaly/attendance, /v1/anomaly/payroll, /v1/chat, /v1/attrition/risk/{id}, /v1/attrition/score, /v1/resume/rank, /v1/paybands/recommend, /v1/forecast/headcount, /v1/monitoring and the /docs page
- API-key protection (X-API-Key header)
- Smoke test with 14 checks, automated tests, weekly monitoring workflow on GitHub Actions
- Model cards for every model in docs/model_cards and final numbers in docs/FINAL_NUMBERS.md

### Not included
- No automatic retraining
- No user accounts or logins, only one shared API key
- No audit log of who asked what

### Known limits
- Monitoring status is ALERT: months_since_last_raise drifts against history and last_performance_rating is missing more often (7.6% to 22.6%)
- Attrition risk is a modest signal (ROC-AUC 0.73): a support signal for HR, never a decision
- Chatbot accuracy is about 0.80 on new questions
- Payroll model alone has precision 0.17: it must be used with the rules
- Free hosting sleeps after inactivity, so the first call can take about a minute
