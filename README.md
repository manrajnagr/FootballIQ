# FootballIQ

A Streamlit football analytics dashboard for exploring club performance and testing how much recent results can tell us about the next match. It covers the Premier League, Ligue 1, Bundesliga, La Liga, Serie A and an experimental MLS feed. Five European seasons are bundled for offline use.

![Premier League dashboard from the running app](docs/screens/overview.png)

## Match centre

Open a match on Overview, Fixtures or Compare clubs. Starting elevens are diagrammed from reported positions and formation, with bench lists, team statistics, individual totals, a timeline and pre-match form. Future games may have no published lineup. A failed report leaves the season data available.

![Lineup comparison from a Premier League match](docs/screens/lineups.png)

Choose **Player heatmaps** in the sidebar for a detailed Bundesliga example. Filter by player, action and period. More recent ESPN coverage is often limited to shots and fouls. Maps show only recorded event locations. Formation dots never enter the calculation.

![Recorded player actions from StatsBomb Open Data](docs/screens/heatmap.png)

Source credit for the featured map goes to [StatsBomb Open Data](https://github.com/statsbomb/open-data). Verify the official [attribution requirements](https://statsbomb.com/media-pack/) before public distribution. [Match data notes](docs/MATCH_ENGINE.md) explain source reconciliation, sampling limits and smoothing. Match reports and maps need internet access. All six competitions use unofficial ESPN match summaries when a matching report exists.

## Quick start

Use CPython 3.12 and a fresh environment. From the directory containing app.py, select the new environment in your editor or activate it in a terminal. On Linux or macOS you can run the following commands.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8506
```

On Windows, create an environment with `py -3.12 -m venv .venv`, select it with **Python: Select Interpreter** in VS Code and open a new activated terminal. Use the same pip and Streamlit commands. The included launch configuration uses the selected interpreter. The local address is [127.0.0.1:8506](http://127.0.0.1:8506/).

With no credentials the default is the 2025/26 Premier League archive. Try **Compare clubs**, then **Match analysis** and **Model report**. The offline report covers all five European leagues. Lineups, event maps and MLS require network access. For live European data and upcoming forecasts, configure FOOTBALL_DATA_TOKEN privately. Provider limits and fixture eligibility apply.

## Deployment

Use the [GitHub and Streamlit Community Cloud checklist](docs/DEPLOYMENT.md) for a future release. The cloud entry point is `app.py` at the repository root. Select Python 3.12. No cloud accounts, secrets, database or training job are needed to run the bundled archive locally. No hosted deployment is claimed.

| Component | Installation and files |
|---|---|
| Streamlit dashboard | requirements.txt pins Streamlit, Plotly, Pandas, NumPy, SciPy, scikit-learn, Requests, urllib3, tzdata and boto3 |
| Model and archive | data/history.csv, data/sources.json, artifacts/model.json, artifacts/metrics.json and artifacts/predictions.csv |
| Quality checks | requirements-dev.txt adds PyTest and Ruff |
| Browser checks | requirements-browser.txt adds Playwright. Chromium is a separate development download |
| Optional cloud writer | aws/requirements.txt isolates Lambda dependencies. See [AWS notes](docs/AWS.md) |

![Venue splits and interactive comparison](docs/screens/compare.png)

## Engineering design

```mermaid
flowchart TD
  A["OpenFootball JSON"] --> B["Validated history CSV"]
  B --> C["Day-batched features"]
  C --> D["Logistic regression"]
  D --> E["JSON model and holdout report"]
  F["European and MLS feeds"] --> G["Provider adapters"]
  G --> H["Cached fixtures and standings"]
  G --> I["Optional Lambda and S3"]
  I --> H
  H --> J["Streamlit and Plotly"]
  B --> J
  E --> J
  K["ESPN match reports"] --> L["Match identity checks"]
  M["StatsBomb events"] --> L
  L --> J
```

Python 3.12, Pandas and NumPy handle match processing. Requests retrieves provider data. scikit-learn fits the classifier. Streamlit renders the interface with Plotly. Optional boto3 code handles storage. Ruff, PyTest and GitHub Actions cover formatting, linting and verification.

- [Adapters](src/api.py) keep authentication headers out of URLs and reject redirects. [Services](src/services.py) cache by competition, season and storage configuration for up to 30 minutes. Cloud access is opt-in.
- [Statistics](src/analytics.py) turn each finished match into two club records. The table uses a win worth three points. The application counts every valid fixture before applying display limits. Duplicate scores collapse, conflicting live rows are excluded and missing scores never become draws.
- [Features](src/model.py) buffer each date before updating club form. [Evaluation](src/evaluation.py) exports plain JSON weights, avoiding pickle execution. [Views](src/views.py) keep presentation separate from calculations. CSV and JSON are sufficient for this local dataset.

## Data and reproducibility

[OpenFootball](https://github.com/openfootball/football.json) identifies the score archive as [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The download script uses revision 254520874b77d916d77ce64888e7889963b4efc6. [The manifest](data/sources.json) lists each URL, raw SHA-256 and row counts. The five European leagues span 2021/22 through 2025/26. Of 8,908 records, 8,897 had usable scores and identifiers. Serie A 2024/25 lacks 10 usable results and Ligue 1 2025/26 lacks one. Historical tables use points, goal difference and goals scored. Deductions and official tie-breaks can change standings.

[football-data.org](https://www.football-data.org/) supplies live European standings and fixtures. Follow the provider's [terms](https://www.football-data.org/terms) and subscription limits. MLS uses [ESPN's unofficial scoreboard](https://www.espn.com/soccer/scoreboard/_/league/usa.1). Coverage can change and include playoffs. No MLS training data is included. Live feeds and club marks are separate from the CC0 archive. Check permission before redistributing them or publishing screenshots. No live API dumps or credentials are bundled.

To reproduce training from the included CSV, run the second command below. The first command refreshes the CSV and manifest from the pinned network source. Run from the project root using the activated environment. Training replaces the generated files in artifacts.

```bash
python scripts/download_history.py
python scripts/train_model.py
```

## Model and findings

[Saved evaluation](artifacts/metrics.json) · [Per-match probabilities](artifacts/predictions.csv) · [Evaluation code](src/evaluation.py)

Each club needs three earlier scores in the same league and season. Up to five games contribute mean points, goals scored, goals conceded and sample size for each side. Separate home and away inputs and the intercept allow an overall venue effect. Same-date scores are held back. Holdout form updates as games finish while scaling and coefficients remain fixed.

A standardized multinomial logistic regression trained on 4,963 matches from 2021/22 through 2023/24. The baseline always uses training class proportions. The 2024/25 validation season contained 1,597 eligible games. The 2025/26 test season contained 1,606. No hyperparameter search was performed.

| Split and method | Accuracy | Log loss | Brier | Calibration error |
|---|---:|---:|---:|---:|
| Validation · training frequencies | 42.33% | 1.0766 | 0.6521 | 1.94% |
| Validation · logistic regression | 48.09% | 1.0333 | 0.6206 | 2.08% |
| Test · training frequencies | 43.59% | 1.0741 | 0.6499 | 0.68% |
| Test · logistic regression | 47.45% | 1.0350 | 0.6222 | 1.12% |

Log loss uses natural logarithms. Brier sums squared errors over the three classes before averaging over games. Top-label expected calibration error weights the absolute confidence–accuracy gap by the number of observations in each of ten equal-width bins. Smaller values are better for all three. The baseline had a smaller calibration gap. The model ranked a draw first correctly in just 1 of 415 drawn matches. Later scheduled games reuse today's form, so their estimates do not simulate intervening results. Injury, lineup and opponent-strength data are absent.

![Holdout report with calibration and confusion matrix](docs/screens/evaluation.png)

## Verification and delivery

| Environment | Checks on 16 December 2026 |
|---|---|
| Windows, Python 3.12.10 | 45 tests passed on a clean Git export. Six sections rendered in Chromium. |
| Emulated Debian Linux x86-64, Python 3.12.15 | 45 tests passed. Streamlit returned a healthy response without API credentials. |
| GitHub Actions and Community Cloud | Configured for a future release. Hosted verification is pending. |

See the [release audit](docs/PROJECT_AUDIT.md#linux-verification) for the Linux setup and scope.

From an initialized Git checkout, run these checks against the packaged files before refreshing the data or training a new model.

```bash
python -m pip install -r requirements-dev.txt
python scripts/check_release.py
ruff check .
ruff format --check .
python -m pytest -q
```

The suite contains 45 tests. The release checks compare saved holdout fixtures with the source scores, validate prediction sums and class ordering, and recompute both methods’ accuracy, loss, Brier score, confusion matrices, calibration bins and expected calibration error. Other tests cover provider shapes, score validation, time boundaries, venue calculations, all archived season totals, model probabilities, independent metric checks, offline navigation, and local and mocked cloud writes.

To refresh screenshots, start the app on port 8506 with Premier League selected by default. Run `python -m pip install -r requirements-browser.txt`, followed by `python -m playwright install chromium --only-shell` and `python scripts/browser_check.py`. By default this replaces the three core screenshots. Set FIQ_SCREENSHOTS to a separate output directory to preserve existing images. FIQ_URL can point to a different local test port. With a current Premier League feed, run `python scripts/match_check.py` for the match-detail flow and two more screenshots.

[CI](.github/workflows/tests.yml) runs on pushes, pull requests and manual dispatch. It checks the source, runs offline tests, retrains, checks the new artifacts and uploads the model output. This workflow has not been run on GitHub. No credentials or paid infrastructure are required for local verification.

Confirm data permissions and costs before sharing. [AWS deployment instructions](docs/AWS.md) cover the optional scheduled snapshot path and least-privilege policies. Local and mocked paths were exercised. No cloud deployment was performed.

## Further work

Evaluate draw calibration using validation data, add a fresh untouched season for future experiments, and replace the experimental MLS adapter with a supported source. Consider official tie-break rules and snapshot age alerts before a public launch.

[Project audit](docs/PROJECT_AUDIT.md) · [Technical case study](docs/ENGINEERING_CASE_STUDY.md) · [Measured results](docs/PROJECT_METRICS.md) · [Demo script](docs/DEMO_SCRIPT.md)
