# Original project audit • 15 December 2026

This describes the original source before the upgrade. For the current release see [deployment preparation](DEPLOYMENT.md).

The Desktop tree is an extracted project without Git metadata. Python 3.12.10, Streamlit, Pandas, Plotly, Requests and scikit-learn. No database. The original .venv has incomplete pip and missing typing_extensions source despite its metadata. With a temporary 4.16.0 overlay all 16 original tests passed. The browser rendered 20 Premier League rows. The original fixture counters truncate at 200.

- Premier League, Ligue 1, Bundesliga, La Liga and Serie A use authenticated football-data.org v4. MLS uses unofficial ESPN. Season fixed at 2026. Crest allowlisting, escaped cards, standings, last five, time zones and basic comparison work. Missing scores and duplicate records need stricter checks.
- scripts/download_history.py targets OpenFootball. src/model.py uses recent points and goals. No local CSV or trained artifacts initially. Training mixes seasons and updates history immediately despite the same-day comment. Only a train/test split. No calibration or validation. joblib ingestion trusts executable data.
- Optional S3 reader uses explicit credentials. Lambda duplicates adapters with fixed year. No deployment confirmed. CI only tests. README_INSTALL.txt and README.txt describe earlier installation steps.
- Local secrets.toml exists and is ignored. Do not distribute it. No Git history available to audit. Review included first-party code, patterns for keys, display of provider errors, external image handling and load boundaries. This is not a penetration test or dependency vulnerability certification.


## GitHub preparation • 16 December 2026

The active project directory had no .git metadata. The other local FootballIQ directories checked also had no .git folder. A new local main branch was initialized with no commits and no remote. No previous commit or reflog was available to inspect. This does not establish whether an older remote or fork contained secrets.

The proposed release was exported using a separate temporary Git index. This leaves the working index untouched. Gitleaks and the repository preflight checked the export and Git candidates respectively. Virtual environments, credentials, local snapshots, editor settings and local caches are excluded. Only the portable launch profile and Streamlit configuration are included. The five PNG screenshots contain image chunks with no embedded text or EXIF metadata.

The clean Windows checkout test used a separate CPython 3.12.10 environment. Installation passed dependency checks. The browser loaded all six sections without a football-data.org token, rendered the saved evaluation charts, loaded a featured match with 22 starters and an event map, and displayed the 30-club MLS feed. The real-time providers, network and coverage can change. No AWS or GitHub hosted workflow ran during preparation.

### Linux verification

An isolated QEMU guest booted a Debian x86-64 Linux 6.1.0-50-amd64 kernel with CPython 3.12.15. Python wheels were resolved for Linux x86-64 against the manylinux 2.28 target and unpacked into the guest's Python installation. No Windows virtual environment or developer credential directory was mounted. Only loopback networking was enabled. The Streamlit process started headless and its health endpoint returned ok. PyTest 9.2.0 ran the full suite including Streamlit AppTest, statistical checks, saved model inference, chart inputs and simulated AWS writes. All 45 tests passed. This verifies Linux execution independently of the Windows host. It does not test external feeds from the cloud, hosted build settings, provider quotas or GitHub Actions.
