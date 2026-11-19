# CortexHR architecture

```mermaid
flowchart LR
  A["HR data files"] --> B["Notebooks 01 to 15: build, test, check fairness"]
  B --> C["7 saved models"]
  C --> D["FastAPI service on Render"]
  K["X-API-Key header"] --> D
  D --> E["HR users: /docs page and API calls"]
  F["GitHub Actions model-monitor, weekly"] --> G["monitoring_latest.json"]
  G --> D
  D -->|"GET /v1/monitoring"| H["Status: OK, WATCH or ALERT"]
  T["smoke_test.py: 14 checks"] --> D
```
