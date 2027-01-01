"""Aggregate flag prevalence across catalog rows before photometric cuts."""

import csv
from pathlib import Path
import json
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent


def aggregate():
    by_file = {}
    summary = {}
    for row in csv.DictReader((ROOT / "windows.csv").open()):
        item = summary.setdefault(
            row["window"], dict(rows=0, zero=0, jump_bit=0, only_jump=0)
        )
        for d in (1, 2):
            filename = f"r{row['visit_id']}_0001_wfi0{d}_f146_cat.parquet"
            if filename not in by_file:
                arr = pq.ParquetFile(ROOT / "data" / filename).read(
                    columns=["image_flags"]
                )["image_flags"]
                assert not arr.null_count
                flags = arr.to_numpy()
                by_file[filename] = dict(
                    rows=len(flags),
                    zero=int((flags == 0).sum()),
                    jump_bit=int(((flags & 4) != 0).sum()),
                    only_jump=int((flags == 4).sum()),
                )
            for k, v in by_file[filename].items():
                item[k] += v
    for item in summary.values():
        for k in ["zero", "jump_bit", "only_jump"]:
            item[k + "_pct"] = 100 * item[k] / item["rows"]
    (ROOT / "results" / "flags.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    print(aggregate())
