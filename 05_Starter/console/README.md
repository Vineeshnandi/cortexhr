# CortexHR Insights Console (Task 19)

A web console for the live CortexHR API. One tab each for attrition risk, anomaly check, HR assistant, resume screener and headcount forecast. A sidebar shows the live service status and the model monitor (OK, WATCH or ALERT).

Live console: https://cortexhr-xc6noalcwnykvkyo5wz4zm.streamlit.app/

Every result carries the label "AI-generated, for human review". Errors show friendly messages, not crashes.

## Settings (never stored in this repository)
| Name | What it is |
|---|---|
| CORTEXHR_API_URL | Address of the live CortexHR API |
| CORTEXHR_API_KEY | Secret key for the API. It lives on the server that runs the console and is never sent to the visitor's browser |

On Streamlit Community Cloud these go in the app's Secrets box. On other hosts, use environment variables.

## Run it on your computer
    pip install -r requirements.txt
    python -m streamlit run app.py
Set the two settings above first.

## Limits
- Demo with synthetic data. Nothing here is real employee information, and nothing here makes a decision about a person.
- The API answers one employee ID at a time, so the risk tab offers example IDs. A "highest-risk people" endpoint is the next step.
- The assistant answers common policy questions only. It cannot look up personal data.
- The free hosts sleep when idle, so the first visit can take about a minute.

## Files
app.py (the console), sample_data.json (example values made by make_sample_data.py from the project's own synthetic files), requirements.txt (pinned versions).
