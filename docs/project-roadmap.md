# Project roadmap

Detailed task list, dependencies, Gantt chart and workload: [semaine1/4-pipeline.md](semaine1/4-pipeline.md) (in French, university deliverable).

| Week | Goal | Milestone |
|---|---|---|
| 1 | Foundations and documentation | Repository initialised; dataset source selected; sample present; data structure validated; description, architecture, mockup and pipeline written; first analysis script working |
| 2 | Core engine | Forecasting models; evaluator; API operational; data processing integrated; real M5 extract converted |
| 3 | Product | Streamlit pages integrated; assistant working; Docker working; MVP demonstrable |
| 4 | Quality and delivery | Tests, evaluation on real data, bug fixing, documentation, deployment, final presentation |

## Backlog after the MVP (not planned for the 4 weeks)

* Intermittent-demand models (Croston / SBA) and a feature-based regressor using promotion, holiday and price.
* Prediction intervals with a validated method, then (only then) probability-based stock-out statements.
* Persist forecast runs and chat history (SQLite).
* Authentication and multi-user support.
