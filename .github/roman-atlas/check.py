"""Smoke-test the actual page and publish the same CSV as the Export menu."""

import ast
import csv
import json
import shutil

from playwright.sync_api import sync_playwright
from refresh import SITE, read_index


def check():
    _, data, _ = read_index()
    records = {p["id"]: p for p in data["programs"]}
    assert len(records) == len(data["programs"]) >= 287
    assert json.loads((SITE / "changes.json").read_text()) == data["refresh"]
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"))
        page = browser.new_page()
        page.set_default_timeout(5000)
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto((SITE / "index.html").resolve().as_uri())
        page.wait_for_selector("#lastRefresh")
        assert data["refresh"]["completed"][:10] in page.inner_text("#lastRefresh")
        page.click('button[data-log="mast"]')
        page.wait_for_selector("#days")
        page.keyboard.press("Escape")
        page.select_option("#sortBy", "id")
        page.click('[data-act="export"]')
        with page.expect_download() as download:
            page.click('[data-export="csv"]')
        csv_path = SITE / "Roman-Programs.csv"
        download.value.save_as(csv_path)
        with csv_path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert [int(r["program_id"]) for r in rows] == sorted(records)
        for row in rows:
            p = records[int(row["program_id"])]
            assert p["title"] and p["status"] and row["status"] == p["status"]
            assert row["mast_datasets"] == str(p.get("mast", {}).get("count", ""))
            assert 1 <= int(row["coverage_of_5"]) <= 5
        for pid, mission in [(1006, "wfi"), (1101, "cgi")]:
            page.fill("#q", str(pid))
            page.click('[data-act="lab"]')
            assert page.input_value("#labMission") == mission
            with page.expect_download() as download:
                page.click('[data-act="notebook"]')
            book = json.loads(download.value.path().read_text())
            assert f"program = {pid}" in book["cells"][1]["source"]
            for cell in book["cells"]:
                if cell["cell_type"] == "code":
                    ast.parse(cell["source"])
            if pid == 1006:
                (SITE / "Roman-Quickstart.ipynb").write_text(
                    json.dumps(book, indent=1, ensure_ascii=False) + "\n"
                )
            page.keyboard.press("Escape")
        assert not errors, errors
        browser.close()
    print(f"CSV, notebook and dashboard verified for {len(records)} records")


if __name__ == "__main__":
    check()
