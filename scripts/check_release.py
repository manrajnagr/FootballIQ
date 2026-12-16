"""Check repository boundaries without printing file contents or secret values."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    "app.py",
    "style.css",
    "requirements.txt",
    ".streamlit/config.toml",
    "data/history.csv",
    "data/sources.json",
    "artifacts/metrics.json",
    "artifacts/model.json",
    "artifacts/predictions.csv",
    "src/__init__.py",
    "src/views.py",
    "src/services.py",
    "src/match_view.py",
    "src/match_data.py",
    "src/evaluation.py",
    "src/model.py",
    "src/analytics.py",
    "src/api.py",
    "src/config.py",
    "src/data.py",
    "src/fixtures_ui.py",
    "src/standings_zones.py",
    "src/storage.py",
    "src/pitch.py",
}
DENIED = re.compile(
    r"(?i)(^|/)(?:\.env[^/]*|\.venv[^/]*|\.local|\.aws|\.ssh|credentials[^/]*|secrets?\.[^/]+|.*\.(?:pem|key|pfx|p12|env|kdbx|joblib|pickle|pkl))($|/)"
)
SENSITIVE = re.compile(
    rb"(?i)(?:[A-Z]:[\\/](?:Users|Documents and Settings)[\\/]|/(?:home|Users)/[^/\s]+/|"
    rb"(?:AKIA|ASIA)[0-9A-Z]{16}|gh[pousr]_[a-z0-9]{30,}|github_pat_[a-z0-9_]{40,}|"
    rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|"
    rb"[a-z0-9_+.%-]+@[a-z0-9.-]+\.[a-z]{2,}|"
    rb"(?:FOOTBALL_DATA_TOKEN|AWS_SECRET_ACCESS_KEY|AWS_SESSION_TOKEN|AWS_ACCESS_KEY_ID|API_KEY|PASSWORD)"
    rb"[\"']?\s*[:=]\s*[\"']?[a-z0-9+/_.=-]{12,})"
)


def main() -> int:
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT
    )
    files = set(tracked.decode().strip("\0").split("\0"))
    errors = [f"Missing from Git candidates: {p}" for p in sorted(REQUIRED - files)]
    for name in sorted(files):
        path = ROOT / name
        if DENIED.search(name) or path.is_symlink() or not path.is_file():
            errors.append(f"Unexpected path: {name}")
            continue
        data = path.read_bytes()
        if name in REQUIRED and (not data or data.startswith(b"version https://git-lfs")):
            errors.append(f"Missing content: {name}")
        if path.suffix.lower() == ".png":
            continue
        for num, line in enumerate(data.splitlines(), 1):
            if SENSITIVE.search(line):
                errors.append(f"Review possible sensitive value at {name}:{num}")
    print(f"Checked {len(files)} Git candidates and {len(REQUIRED)} required paths.")
    for error in errors:
        print(error)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
