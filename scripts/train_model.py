import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evaluation import fit  # noqa: E402
from src.model import create_training_rows  # noqa: E402


def main() -> None:
    f = ROOT / "data/history.csv"
    raw = pd.read_csv(f)
    model, report, predictions = fit(create_training_rows(raw))
    report.update(matches=len(raw), sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    dest = ROOT / "artifacts"
    dest.mkdir(exist_ok=True)
    for name, doc in [("model", model), ("metrics", report)]:
        tmp = dest / f"{name}.tmp"
        tmp.write_text(json.dumps(doc, indent=2, allow_nan=False), encoding="utf8")
        tmp.replace(dest / f"{name}.json")
    predictions.to_csv(dest / "predictions.csv", index=False, lineterminator="\n")
    print(report["splits"])
    for split in ["validation", "test"]:
        for k, r in report[split].items():
            print(split, k, {m: v for m, v in r.items() if m != "calibration"})


if __name__ == "__main__":
    main()
