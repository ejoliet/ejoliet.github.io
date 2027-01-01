"""Refresh the self-contained Roman Atlas. Run from the repository root."""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import local
from urllib.parse import urljoin
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

SITE = Path("roman-atlas")
ST = "https://www.stsci.edu/roman-program-info/"
IPAC = "https://roman.ipac.caltech.edu"
S3 = "https://stpubdata.s3.amazonaws.com/?list-type=2&delimiter=/&prefix=roman/public/"
MARKER = 'id="catalog">'


def now():
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


# Requests are sequential inside a worker. Reuse its connections rather than
# negotiating hundreds of TLS handshakes with the same program server.
worker = local()


def request(url, payload=None, params=None):
    if not hasattr(worker, "session"):
        worker.session = requests.Session()
    program_server = url.startswith(ST)
    attempts = 2 if program_server else 3
    for attempt in range(attempts):
        time.sleep(3**attempt if attempt else (0.55 if program_server else 0.25))
        try:
            response = worker.session.request(
                "POST" if payload else "GET",
                url,
                json=payload,
                params=params,
                timeout=(5, 30) if program_server else (10, 90),
                headers={"User-Agent": "RomanAtlas/1.0 (+https://ejoliet.github.io/roman-atlas/)"},
            )
            response.raise_for_status()
            return response.content
        except requests.RequestException as exc:
            if attempt == attempts - 1 or (
                exc.response is not None and exc.response.status_code == 404
            ):
                raise


def mast_count(item):
    pid, instrument = item
    url = f"https://mast.stsci.edu/search/roman_{instrument}/api/v0.1/search"
    payload = {"conditions": [{"program": pid}], "count_only": True}
    data = json.loads(request(url, payload))
    total = data["totalResults"]
    if (
        type(total) is not int
        or total < 0
        or data["search_params"]["conditions"] != payload["conditions"]
    ):
        raise ValueError(f"Unexpected MAST response for {pid}")
    return total


def instrument(p):
    return "cgi" if "CGI" in p["code"] else "wfi"


def read_index():
    head, rest = (SITE / "index.html").read_text().split(MARKER, 1)
    body, tail = rest.split("</script>", 1)
    return head, json.loads(body), tail


def clean(s):
    return (
        " ".join(str(s or "").split())
        .replace("â??", "–")
        .replace("â\x80\x93", "–")
        .replace("â\x80\x99", "’")
        .replace("â€™", "’")
    )


def text(tag):
    return clean(tag.get_text(" ", strip=True)) if tag else ""


def document(url):
    return BeautifulSoup(request(url).decode("utf-8", errors="replace"), "html.parser")


def awards(cycles):
    found = {}
    for cycle in sorted(cycles | {max(cycles) + 1}):
        prefix = f"/cycle{cycle}-approved-programs"
        try:
            page = document(IPAC + prefix)
        except requests.HTTPError as exc:
            if exc.response.status_code == 404 and cycle not in cycles:
                continue
            raise
        for tr in page.select("tbody tr"):
            cols = [text(x) for x in tr.select("td")]
            if len(cols) < 4 or not cols[0].isdigit():
                continue
            pid, title, pi, kind = cols[:4]
            analysis = "analysis" in kind.lower()
            found[int(pid)] = {
                "id": int(pid),
                "gi": IPAC + prefix + "/" + pid,
                "pi": pi,
                "cycle": str(cycle),
                "status": "Approved",
                "title": title,
                "code": "GI/AR" if analysis else "GI/OR",
                "type": "Analysis" if analysis else "GI survey",
            }
        if cycle in cycles and not any(int(p["cycle"]) == cycle for p in found.values()):
            raise ValueError(f"Missing IPAC Cycle {cycle} selection table")
    return found


def enrich_award(p):
    doc = document(p["gi"])
    rows = {text(r.th): r.td for r in doc.select("tr") if r.th and r.td}
    if text(rows.get("Program ID")) != str(p["id"]):
        raise ValueError("Wrong IPAC program")
    for field, label in [
        ("pi", "Principal Investigator"),
        ("org", "PI Institution"),
        ("size", "Category"),
        ("topic", "Science Category"),
        ("award", "Hours"),
    ]:
        if text(rows.get(label)):
            p[field] = text(rows[label])
    p["hasAbstract"] = len(text(rows.get("Abstract"))) > 70
    p["team"] = []
    for key, role in [("Co-Primary Investigators", "Co-PI"), ("Co-Investigators", "Co-I")]:
        if key in rows:
            for li in rows[key].select("li"):
                name, _, org = text(li).partition(" (")
                p["team"].append([role, name, org.removesuffix(")")])


def program(pid):
    url = ST + f"program/?program={pid}"
    doc = document(url)
    if not doc.h1 and "isn't available via this interface" in text(doc):
        return None
    code, number = text(doc.h1).rsplit(" ", 1)
    if number != str(pid) or not re.fullmatch(r"[A-Z0-9/-]+", code):
        raise ValueError(f"Wrong program page {pid}")

    def field(key):
        tag = doc.find("b", string=key + ":")
        return clean(tag.next_sibling) if tag and isinstance(tag.next_sibling, str) else ""

    kind = {
        "COM": "Commissioning",
        "CAL": "Calibration",
        "CCS": "Community survey",
        "ENG": "Engineering",
        "CGI": "Coronagraph",
        "GI": "GI survey",
    }.get(code.split("/")[0], "Other")
    if code == "GI/AR":
        kind = "Analysis"
    if code == "GI/CR":
        kind = "Community survey"
    status_tag = doc.find("b", string="Program Status:")
    status = text(status_tag.find_next("a")) if status_tag else ""
    if kind != "Analysis" and not status:
        raise ValueError(f"Missing status for {pid}")
    status = status.replace("Program has been Completed", "Completed")
    result = {
        "id": pid,
        "info": url,
        "code": code,
        "title": field("Title"),
        "cycle": field("Cycle"),
        "type": kind,
        "status": status or "Approved",
        "pi": field("Principal Investigator"),
        "org": field("PI Institution"),
    }
    if not result["title"] or not result["cycle"].isdigit():
        raise ValueError(f"Missing title or cycle for {pid}")
    for label, key in [("Internal Allocation", "internal"), ("External Allocation", "hours")]:
        value = field(label).split(" ")[0].replace(",", "")
        if value:
            float(value)
        result[key] = value
    coord = doc.select_one('a[href*="#contacts"]')
    if coord:
        result["coordinator"] = clean(coord.parent.next_sibling)
    for tag in doc.select("main a[href]"):
        link = urljoin(ST, tag["href"])
        if not link.startswith(ST) or "download=" in link:
            continue
        for section, key in [
            ("/apt/", "apt"),
            ("/pdf/", "pdf"),
            ("/segments/", "segLink"),
            ("/allocation-history/", "allocLink"),
            ("/investigators/", "invLink"),
        ]:
            if section in link:
                result[key] = link
    return result


def segments(pid):
    doc = document(ST + f"segments/?program={pid}")
    rows = []
    if "No Segment Status Information Available" in text(doc):
        return []
    if not doc.select_one("th.seg-id-col"):
        raise ValueError("Missing segment table")
    for tr in doc.select("table tr"):
        cols = [
            " · ".join(clean(t) for t in td.stripped_strings if clean(t)) for td in tr.select("td")
        ]
        if not cols:
            continue
        if not 8 <= len(cols) <= 10 or not cols[0].startswith(str(pid) + "."):
            raise ValueError("Unexpected segment record")
        row = cols[:1] + cols[4:]
        if len(row) > 5:
            row[5] = re.sub(r" \(\d{4}\.\d+ - [^)]*\)", "", row[5])
        rows.append(row)
    return rows


def folders(path):
    names, token = [], None
    while True:
        params = {"continuation-token": token} if token else None
        root = ElementTree.fromstring(request(S3 + path, params=params))
        if root.findtext("{*}Prefix") != "roman/public/" + path:
            raise ValueError("Wrong bucket response")
        names.extend(
            node.text.rstrip("/").split("/")[-1]
            for node in root.findall("{*}CommonPrefixes/{*}Prefix")
        )
        if root.findtext("{*}IsTruncated") == "false":
            return names
        token = root.findtext("{*}NextContinuationToken")
        if not token:
            raise ValueError("Incomplete S3 listing")


def storage(p):
    result = {}
    for level in folders(str(p["id"]) + "/"):
        if not re.fullmatch(r"L[0-9][a-zA-Z]?", level):
            continue
        existing = p.get("levels", {}).get(level)
        if existing:
            result[level] = existing
            continue
        url = S3 + f"{p['id']}/{level}/&max-keys=2"
        root = ElementTree.fromstring(request(url))
        result[level] = [
            [
                node.findtext("{*}Key").split("/")[-1],
                int(node.findtext("{*}Size")),
                node.findtext("{*}LastModified")[:10],
            ]
            for node in root.findall("{*}Contents")
        ]
    return result


def recent_mast(instr):
    if instr == "wfi":
        params = {
            "REQUEST": "doQuery",
            "LANG": "ADQL",
            "FORMAT": "csv",
            "QUERY": "SELECT DISTINCT prpID FROM dbo.caomObservation WHERE collection='ROMAN'",
        }
        table = request("https://mast.stsci.edu/vo-tap/api/v0.1/caom/sync", params=params)
        rows = table.decode().splitlines()
        if not rows or rows[0].lower() != "prpid":
            raise ValueError("Invalid MAST program table")
        return {int(s) for s in rows[1:] if s.isdigit()}
    payload = {
        "conditions": [{"program": ">=1"}],
        "sort_by": ["visit_start_time_mjd"],
        "sort_desc": [True],
        "skip_count": True,
        "select_cols": ["program"],
        "limit": 2000,
    }
    data = json.loads(
        request(f"https://mast.stsci.edu/search/roman_{instr}/api/v0.1/search", payload)
    )
    return {int(r["program"]) for r in data["results"] if r.get("program")}


def parallel(fn, items, workers=3):
    def attempt(key):
        try:
            return key, fn(key)
        except (
            ValueError,
            KeyError,
            IndexError,
            requests.RequestException,
            ElementTree.ParseError,
        ) as exc:
            print(f"::warning::{fn.__name__} {key} returned {type(exc).__name__}", flush=True)
            return key, None

    with ThreadPoolExecutor(workers) as pool:
        return dict(pool.map(attempt, sorted(items)))


def changes(old, new, at):
    events = []
    for pid, p in new.items():
        before = old.get(pid)
        if before is None:
            events.append({"id": pid, "kind": "new", "after": p["title"]})
        elif p["status"] != before["status"] and p.get("statusAt") == at:
            events.append(
                {"id": pid, "kind": "status", "before": before["status"], "after": p["status"]}
            )
        previous = (before or {}).get("mast", {})
        current = p.get("mast", {})
        if current.get("at") != at:
            continue
        # Unknown counts establish a baseline. A new ID with data is also a discovery.
        count = previous.get("count", 0 if before is None else None)
        if (
            count is not None
            and current["count"] > count
            and previous.get("mission", current["mission"]) == current["mission"]
        ):
            events.append({"id": pid, "kind": "mast", "before": count, "after": current["count"]})
    return [dict(at=at, **event) for event in events]


def candidates(ids):
    # Probe only the next few IDs per existing STScI allocation block.
    result = {1100, 1202}
    for block in {i // 100 for i in ids if i < 10000}:
        high = max(i for i in ids if i // 100 == block)
        result.update(range(high + 1, high + 4))
        if block == 14:
            result.add((high // 10 + 1) * 10)
    return result - ids


def update(data):
    old = {p["id"]: p for p in data["programs"]}
    records = {pid: dict(p) for pid, p in old.items()}
    known = set(records)
    previous = data.get("refresh", {})
    at = now()
    issues = {}
    selected = awards({int(p["cycle"]) for p in old.values() if p.get("gi")})
    if not {p["id"] for p in old.values() if p.get("gi")} <= selected.keys():
        raise ValueError("IPAC selection lost records. Check the source before publishing.")
    for pid, award in selected.items():
        if not records.get(pid, {}).get("gi"):
            enrich_award(award)
            records[pid] = {**award, **records.get(pid, {})}
        if records[pid]["type"] == "Analysis":
            records[pid].update(status="Approved", statusAt=at)

    public = {int(x) for x in folders("") if x.isdigit()}
    if len(public) < 0.8 * sum(bool(p.get("levels")) for p in old.values()):
        raise ValueError("Incomplete S3 directory")
    found = parallel(recent_mast, ["cgi", "wfi"], 2)
    for key, value in found.items():
        if value is None:
            issues.setdefault("Archive discovery", []).append(key.upper())
    recent = set().union(*(v or set() for v in found.values()))
    required = {i for i, p in records.items() if p["type"] != "Analysis"} | (records.keys() - known)
    search = required | public | recent | candidates(known)
    print(f"Checking {len(search)} STScI records", flush=True)
    states = parallel(program, search, 2)
    retry = {pid for pid in required if not states[pid]}
    if retry:
        print(f"Rechecking {len(retry)} missed program records sequentially", flush=True)
        time.sleep(15)
        states.update(parallel(program, retry, 1))
    failed = []
    for pid, state in states.items():
        if not state:
            if pid in required:
                failed.append(pid)
            if pid not in records and pid in (recent | public):
                instr = "CGI" if pid in (found["cgi"] or set()) else "WFI"
                records[pid] = {
                    "id": pid,
                    "code": instr,
                    "title": f"Roman {instr} program {pid}",
                    "status": "Unlisted",
                    "type": "Other",
                    "cycle": "?",
                    "pi": "",
                    "org": "",
                    "info": ST + f"program/?program={pid}",
                }
            continue
        p = records.setdefault(pid, {})
        if p.get("gi"):
            for key in ("pi", "org"):
                state[key] = p.get(key) or state[key]
            if p["type"] == "Analysis":
                state["title"] = p["title"]
        p.update(state, statusAt=at)
    if len(failed) > max(4, len(required) * 0.1):
        raise ValueError("Too many failed STScI lookups")
    if failed:
        issues["Program status"] = failed

    observing = {i for i, p in records.items() if p["type"] != "Analysis"}
    print(f"Checking {len(observing)} MAST programs", flush=True)
    lookups = [(pid, instrument(records[pid])) for pid in observing]
    counts = parallel(mast_count, lookups, 3)
    missing = [item for item, count in counts.items() if count is None]
    if missing:
        counts.update(parallel(mast_count, missing, 1))
    stale = []
    for (pid, instr), count in counts.items():
        p = records[pid]
        if count is None:
            stale.append(pid)
            continue
        p["mast"] = {"count": count, "mission": instr, "at": at}
    if len(stale) > max(3, len(observing) * 0.05) or not any(counts.values()):
        raise ValueError("MAST coverage too low to publish")
    if stale:
        issues["MAST counts"] = stale

    print("Checking public folders and segment reports", flush=True)
    levels = parallel(lambda i: storage(records[i]), public)
    for pid in observing:
        p = records[pid]
        if pid not in public:
            p.pop("levels", None)
        elif levels.get(pid):
            p["levels"] = levels[pid]
        else:
            issues.setdefault("Storage listings", []).append(pid)

    # Retry missing reports weekly. STScI consistently serves errors for some plans.
    segment_ids = {
        pid
        for pid in observing
        if records[pid].get("segLink")
        and ("segments" in records[pid] or pid not in known or datetime.now(UTC).weekday() == 0)
    }
    for pid, rows in parallel(segments, segment_ids, 2).items():
        if rows is not None and (rows or not records[pid].get("segments")):
            records[pid].update(segments=rows, segmentsAt=at)
        elif "segments" in records[pid]:
            issues.setdefault("Segment reports", []).append(pid)

    events = changes(old, records, at)
    cutoff = (datetime.fromisoformat(at) - timedelta(days=30)).isoformat()
    history = events + [e for e in previous.get("history", []) if e["at"] >= cutoff]
    data["programs"] = [records[i] for i in sorted(records)]
    data["refresh"] = {
        "at": at,
        "completed": now(),
        "baseline": previous.get("baseline", at),
        "history": history,
        "issues": issues,
    }
    print(
        f"{len(records)} programs, {len(events)} changes. Unavailable checks: {issues}", flush=True
    )


def main():
    head, data, tail = read_index()
    update(data)
    catalog = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    (SITE / "index.html").write_text(head + MARKER + catalog + "</script>" + tail)
    (SITE / "changes.json").write_text(
        json.dumps(data["refresh"], indent=2, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    main()
