"""Normalize A1 records and merge confirmed print dates."""
import datetime as dt
import json
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from urllib.parse import urlencode, urlsplit

from topics import match, is_roman

PHOTOS = Path(__file__).with_name('photo-index.json')

def media_text(value):
    """Collect captions and alt text across the Archive API's media formats."""
    if isinstance(value, list):
        for item in value:
            yield from media_text(item)
    elif isinstance(value, dict):
        for field, item in value.items():
            if field in ('caption','alt','alt_text','altText','description') and isinstance(item,str):
                yield item.strip()
            elif isinstance(item,(list,dict)):
                yield from media_text(item)

def from_document(doc):
    """Return the issue date and compact reference, keeping the A1 requirement."""
    section = str(doc.get('print_section') or '').strip().upper()
    page = str(doc.get('print_page') or '').strip().upper()
    if page not in ('1','A1') or (section not in ('A','1') and not (page=='A1' and not section)):
        return
    published = (doc.get('pub_date') or '')[:10]
    printed = (doc.get('print_date') or '')[:10]
    date = printed or published
    try:
        dt.date.fromisoformat(date)
        if published:
            dt.date.fromisoformat(published)
    except ValueError:
        return
    url = urlsplit(doc.get('web_url') or '')
    if url.hostname in {'www.nytimes.com','nytimes.com'} and url.path:
        path = url.path.lstrip('/')
    elif url.netloc=='nyti.ms' and url.scheme=='https' and url.path:
        path = 'https://nyti.ms'+url.path
    else:
        return
    head = doc.get('headline') or {}
    main = (head.get('main') or '').strip()
    captions = [s for s in [doc.get('caption'), *media_text(doc.get('multimedia'))] if s]
    title = (head.get('print_headline') or main or next(iter(captions),'')).strip()
    if not title:
        return
    ref = [title,path,section]
    keywords = [k.get('value') if isinstance(k,dict) else k for k in doc.get('keywords') or []]
    fields = list(dict.fromkeys(s for s in [title, main, *captions, *keywords] if isinstance(s,str) and s))
    # Prefer an explicit mission name to a generic astronomy tag in a headline.
    roman = any(is_roman(s) for s in fields)
    hits = [(s,label) for s in fields if (label:=match(s))]
    if roman or hits:
        topic,asset = ('Telescopes','roman') if roman else hits[0][1]
        aliases = [s for s,label in hits if s!=title]
        if main and main!=title and main not in aliases:
            aliases.insert(0,main)
        if roman:
            aliases.append('Nancy Grace Roman Space Telescope WFIRST NASA')
        ref.extend([topic,asset,' • '.join(aliases)])
        if printed:
            ref.append({'published':published})
    return date,ref

def add_photos(picks,issues):
    """Apply reader-supplied print dates without moving the Archive API cursor."""
    photos=json.loads(PHOTOS.read_text())
    photos_order=[p['print_date'] for p in photos]
    for photo in photos:
        day,ref=from_document(photo)
        ref[0]=photo['caption']
        ref[5]=photo['headline']['main']+' • '+photo['aliases']
        ref[6].update(source=photo['source'],credit=photo['credit'],
                      imageLabel=photo['image_label'],sourceLabel=photo['source_label'])
        if photo.get('article_page'):
            ref[6]['articlePage']=photo['article_page']
        for date in {day,photo['pub_date']}:
            if date in issues:
                issues[date]=[r for r in issues[date] if r[1]!=ref[1] and photo['headline']['main'] not in (r[0], *(r[5].split(' • ') if len(r)>5 else []))]
                if not issues[date]:
                    del issues[date]
        issues.setdefault(day,[]).insert(0,ref)
        if day not in picks:
            picks.insert(photos_order.index(day),day)

    # Only reviewed matches go live. Keep all existing stories for each date.
    scans=json.loads(PHOTOS.with_name('scan-index.json').read_text())
    for day,entry in scans.items():
        dt.date.fromisoformat(day)
        if 'revision' in entry and not re.fullmatch('[0-9a-f]{40}',entry['revision']):
            raise ValueError('Invalid scan revision on '+day)
        path='issue/todayspaper/'+day.replace('-','/')+'/todays-new-york-times'
        details=dict(published='',scan=entry.get('revision',True),kind=entry['kind'])
        aliases=entry['aliases']
        article=entry.get('article')
        if article:
            # Move the linked story off its web date and onto printed A1.
            published=article[:10].replace('/','-')
            details.update(published=published,article=True)
            for old_date in {published,day}:
                old=issues.get(old_date,[])
                for row in old:
                    if row[1]==article and row[0]!=entry['title']:
                        aliases+=' • '+row[0]
                    elif row[1]==article and len(row)>5:
                        aliases=row[5]
                if old:
                    issues[old_date]=[row for row in old if row[1]!=article]
                    if not issues[old_date]:
                        del issues[old_date]
        ref=[entry['title'],article or path,'A',entry['topic'],entry['image'],aliases,details]
        rows=issues.get(day,[])
        issues[day]=[ref]+[r for r in rows if r[1]!=path]


def month_records(year,month,api_key):
    url = f'https://api.nytimes.com/svc/archive/v1/{year}/{month}.json?'+urlencode({'api-key':api_key})
    try:
        with urlopen(url,timeout=90) as response:
            payload = json.load(response)
        docs = payload['response']['docs']
        if not isinstance(docs,list):
            raise ValueError()
        return docs
    except HTTPError as e:
        raise SystemExit(f'Times Archive API returned HTTP {e.code} for {year}-{month:02}. Check Archive API access and rate limits.') from None
    except (URLError,TimeoutError,KeyError,ValueError):
        raise SystemExit(f'Could not load Archive API data for {year}-{month:02}. The catalog was left unchanged.') from None

missions = re.compile(r"\b(?:astronauts?|apollo|skylab|nasa|missions?|spacecraft|rockets?|soviet space|satellites?|spacex|artemis|voyager|landers?|landing|probes?|rovers?|shuttle|mariner|pioneer [0-9]+|new horizons|cassini|perseverance|orbiters?|launch(?:es|ed)?)\b",re.I)
def in_topic(topic,a):
    if not topic:return True
    if len(a)<4:return False
    if topic=='Page-one photos':
        return len(a)>6 and isinstance(a[6],dict) and (a[6].get('kind')=='Photo' or 'source' in a[6])
    return a[3]==topic or (topic=='Space exploration' and missions.search(a[0]+' '+a[5]))
