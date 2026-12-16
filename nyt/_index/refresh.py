"""Refresh the single-file reader from saved Archive API responses or a live import.

Run python3 nyt/_index/refresh.py [monthly-response.json ...] to merge local
records and reapply photo-index.json. With --fetch and NYT_API_KEY, fetch
from the last bulk month through today. Review the diff before publishing.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import time
from indexer import add_photos, from_document, in_topic, month_records

PAGE = Path(__file__).resolve().parents[1] / 'index.html'
DATA = '<script id="skyData" type="application/json">'
STATS = 'const stats='


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c').replace('\u2028',r'\u2028').replace('\u2029',r'\u2029')


def refresh(page, files=(), fetch=False):
    before, marker, body = page.read_text().partition(DATA)
    payload, end, after = body.partition('</script>')
    if not marker or not end:
        raise ValueError('Missing embedded index')
    issues = json.loads(payload)
    start = after.index(STATS) + len(STATS)
    stats, length = json.JSONDecoder().raw_decode(after[start:])
    picks = list(issues)
    known = {r[1]: (day, r) for day, rows in issues.items() for r in rows}

    def merge(docs):
        for doc in docs:
            pair = from_document(doc)
            if not pair:
                continue
            day, row = pair
            if day > dt.date.today().isoformat():
                continue
            if row[1] in known:
                prev_day, old = known[row[1]]
                # Allow a newly supplied caption or print date to improve a match.
                if len(row)==3 or (len(old)>3 and len(row)<7 and row[4]!='roman'):
                    continue
                if len(old)>6 and isinstance(old[6],dict) and len(row)<7:
                    continue
                issues[prev_day].remove(old)
            issues.setdefault(day, []).append(row)
            known[row[1]] = day, row

    for source in files:
        merge(json.loads(source.read_text())['response']['docs'])
    if fetch:
        key = os.environ.get('NYT_API_KEY')
        if not key:
            raise SystemExit('Set NYT_API_KEY for Archive API access.')
        month = dt.date.fromisoformat(stats['bulkLast']).replace(day=1)
        today = dt.date.today()
        while month <= today:
            print('Importing',month.strftime('%Y-%m'),flush=True)
            merge(month_records(month.year,month.month,key))
            month = (month + dt.timedelta(days=32)).replace(day=1)
            if month<=today:
                time.sleep(13)
        stats['bulkLast'] = today.isoformat()

    add_photos(picks,issues)
    for day in sorted(set(issues)-set(picks),reverse=True):
        picks.append(day)
    sky = {}
    for day in picks:
        rows = issues.get(day,[])
        if not any(len(r)>3 for r in rows):
            continue
        for row in rows:
            if len(row)>3 and not isinstance(row[-1],bool):
                row.append(bool(in_topic('Space exploration',row)))
        sky[day] = rows
    stats['last'] = max(stats['bulkLast'], max(sky))
    after = after[:start] + encode(stats) + after[start+length:]
    temp = page.with_suffix('.partial')
    temp.write_text(before+marker+encode(sky)+end+after)
    temp.replace(page)
    print(len(sky),'astronomy dates')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files',nargs='*',type=Path)
    parser.add_argument('--fetch',action='store_true')
    args=parser.parse_args()
    refresh(PAGE,args.files,args.fetch)
