# FootballIQ deployment guide

The application is a Streamlit service. The source tree contains everything needed for its default archive and model report. The instructions below describe a future release. Preparing this project does not create a GitHub repository online, a Streamlit service or any AWS resources.

## 1. Verify the project locally

Use CPython 3.12. Run commands at the directory containing app.py. An isolated environment outside the checkout works. With that environment selected, run

```sh
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8506
```

Use a second terminal for the checks below. On a ZIP extraction initialize a new local Git repository first if there is no existing Git metadata. Never initialize inside an existing checkout of another project.

```sh
git status --short --untracked-files=all
python scripts/check_release.py
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check .
ruff format --check .
```

The preflight inspects tracked and nonignored files, detects missing runtime assets and checks for common credential and privacy patterns. A pattern scan cannot prove that a file is safe. Inspect the actual staged diff and images before publication. Public football player names are expected in match screenshots.

## 2. Review the GitHub payload

- Keep app.py, style.css, requirements.txt, .streamlit/config.toml and src/ at the repository root alongside data/ and artifacts/. Retain .github/workflows/tests.yml for Ubuntu verification. Hidden folders matter when extracting the ZIP.
- Verify that history.csv, sources.json, model.json, metrics.json and predictions.csv are present as normal Git files. A local ignored file or a Git LFS pointer is insufficient.
- Keep .env files, credential files, .streamlit/secrets.toml, virtual environments and .local/ snapshots private. Use separate local settings for each developer. Do not paste credentials in commit messages or support logs.
- Check the name and email that Git will attach to a commit. Use a GitHub-provided private commit email if appropriate. The project preflight does not scan commit author metadata.
- If a pre-existing remote is discovered, inspect all its branches and tags for secrets before merging this tree. Revoke or rotate a confirmed exposed credential first. History cleanup requires separate approval.
- After approval, create or select the intended GitHub repository and review visibility. Start private until data and screenshot permissions are confirmed. Review staged names with `git diff --cached --name-only` and content with `git diff --cached`. After the first approved commit and push, confirm the branch contains the runtime files and inspect the Verify FootballIQ workflow. It tests on Ubuntu and never deploys.

## 3. Streamlit Community Cloud settings

When authorized to publish, use [Community Cloud](https://share.streamlit.io/) and select the GitHub repository and branch containing this tree. Keep the app private until ready to share.

| Setting | Value |
|---|---|
| Repository | The approved GitHub owner and repository |
| Branch | main, or the branch actually containing the release |
| Main file path | app.py |
| Advanced settings, Python | 3.12 |
| Dependency file | requirements.txt at repository root |
| Working directory | Repository root |
| Runtime configuration | .streamlit/config.toml |
| Secrets | Blank for archive mode |

Community Cloud manages its own host address and port. Do not set the local loopback address, port 8506 or a local interpreter path in cloud configuration. No startup training, shell bootstrap or writable database is required. The root pyproject.toml holds tool configuration. Keep requirements.txt as the primary dependency file and avoid adding higher-priority lockfiles without updating the installation procedure.

### Optional settings

| Key | When needed |
|---|---|
| FOOTBALL_DATA_TOKEN | Current European standings and fixtures via football-data.org. Upcoming forecasts require eligible fixtures. |
| FIQ_SEASON | Optional start year, as a quoted string. Default is "2026". |
| FIQ_USE_S3 | Leave unset or "0" for direct providers. Set to "1" only for a separately approved snapshot service. |
| S3_BUCKET, AWS_REGION | Required configuration for snapshot mode. Region defaults to us-east-1. |

For live European data put only the following line with the real value in the private **Secrets** field under Advanced settings, or in an ignored local .streamlit/secrets.toml file. Omit the line completely in archive mode.

```toml
FOOTBALL_DATA_TOKEN = "<replace privately>"
```

No AWS keys are required for the standard app. The optional S3 reader uses boto3's credential chain. Configure read-only access to the five snapshot objects only after approval. Never ship a local AWS profile or long-lived credentials. See [AWS.md](AWS.md) for the separate writer and permissions.

When the token and snapshot are absent, selecting the current European season requests [OpenFootball](https://github.com/openfootball/football.json) (CC0). The table uses only recorded results with kickoff times. It can lag significantly and excludes points deductions. Fixtures without a time are omitted. The coverage warning applies to forecasts too. Set the token at the top level in Streamlit Community Cloud under **Manage app → Settings → Secrets** and restart to get the authenticated feed.

Club artwork uses the [source catalog](../src/crests.json). Each PNG is a Wikimedia Commons thumbnail of a logo marked public domain for simple shapes or lettering. Trademarks remain with the clubs. These identifiers can reflect current branding even in older matches. Keep static serving enabled and the case of filenames intact. Only public files belong in the static directory. Unreviewed provider URLs are excluded even if a feed supplies them. [Provider terms, section 9.2](https://www.football-data.org/about) require separate consent. Only add approved artwork with documented provenance.

## 4. Acceptance checks after a future release

1. Start without secrets. Open Premier League 2025/26 and check the 20-club table. Compare clubs and switch to Model report. Confirm 1,606 test games and 47.45% accuracy.
2. Select a European archive match. The score and pre-match form should remain usable if match enrichment fails. Confirm network availability before testing live details.
3. Try Player heatmaps for Leverkusen against Bayern. Select Pass and First half. These are event locations. ESPN and StatsBomb availability varies.
4. With a valid provider token, test all five current European competitions and upcoming estimates. Test MLS separately. Its unofficial feed has no trained forecast model.
5. Check the deployment logs for dependency, path and rate limit errors. Do not share raw logs before redaction. Do not make a public application claim until the intended URL has been tested by a second viewer with the expected access.

## Failure handling

- For dependency errors confirm the Python minor version and root requirements file. Reproduce in a fresh environment. Do not upload a local virtual environment.
- For missing files verify exact capitalization and Git tracking. Recheck the source hash and JSON artifacts before any retraining.
- For HTTP 401, 403 or 429 check plan coverage, private settings and provider quotas. Archive mode is available without these services.
- For a failed future update, restore an approved known-good release through normal reviewed Git changes. No force push is necessary.

[Community Cloud dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) · [Create an app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Manage secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
