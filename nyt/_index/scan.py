"""Find candidates on page one. See README.md for batch use and review."""
import argparse
import csv
from datetime import date, timedelta
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.error import URLError
from urllib.request import urlopen

import pymupdf as pdf

# Keep these independent of article classification. For example, a short photo
# caption can mention a satellite without giving the title of the story inside.
PATTERN = re.compile(
    r"\b(?:heat map of (?:the )?(?:universe|cosmos)|planck (?:satellite|mission|telescope)|"
    r"cosmic microwave|big bang|early universe|infant universe|universe as an infant|"
    r"cosmos|cosmic|nebulae?|supernovae?|galax(?:y|ies)|milky way|black holes?|"
    r"astronom(?:y|ers?|ical)|astrophysic\w*|observatory|telescopes?|wfirst|"
    r"solar (?:storm|flare|system|eclipse)|aurora borealis|northern lights|eclipses?|"
    r"asteroids?|comets?|meteor(?:ite| shower)?s?|exoplanets?|saturn|jupiter|neptune|"
    r"pluto|venus|mars|martian|moon(?:walk|shot|rise)?|lunar|sunspots?|"
    r"nasa|spacex|artemis|voyager [12]|astronauts?|cosmonauts?|starship|"
    r"space(?:craft|flight|walk|ship| station| shuttle| mission| exploration)|"
    r"outer space|into orbit|rocket launch|meteor shower|hubble|james webb|starliner|perseids|auroras?|geomagnetic storm|blue origin)\b", re.I)
STAMP = re.compile(r'(\d{4}-\d\d-\d\d)\s*[,.;]?\s*A\s*[,.;]?\s*00[1Il]',re.I)
OMIT = re.compile(r'\b(?:Asteroid City|Super Mario Galaxy|Syrian Observatory|Ban Ki.moon|Moon Jae.in|Mars Inc|Los Angeles Galaxy)\b',re.I)
VERSION = 1


def ocr_lines(tsv):
    """Preserve coordinates to separate A1 from the back page in a spread."""
    lines = {}
    width = height = 0
    for row in csv.DictReader(io.StringIO(tsv), delimiter='\t',quoting=csv.QUOTE_NONE):
        if row['level']=='1':
            width,height = int(row['width']),int(row['height'])
        if row['level']!='5' or not row['text']:
            continue
        key = tuple(row[k] for k in ('block_num','par_num','line_num'))
        lines.setdefault(key,[]).append(row)
    result=[]
    for words in lines.values():
        left=min(int(w['left']) for w in words)
        top=min(int(w['top']) for w in words)
        result.append((left,top,' '.join(w['text'] for w in words)))
    return result,width,height


def read_page(data):
    with pdf.open(stream=data) as doc:
        page = doc[0]
        lines=[]
        for block in page.get_text('dict',flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)['blocks']:
            for line in block.get('lines',[]):
                text=''.join(span['text'] for span in line['spans'])
                lines.append((*line['bbox'][:2],text))
        if sum(len(s.split()) for _,_,s in lines if '�' not in s)>180:
            return 'text',lines,page.rect.width,page.rect.height
        # Render only page one, and avoid upscaling an existing raster scan.
        if doc.is_pdf:
            scale=min(2.25,3600/page.rect.height,4300/page.rect.width)
            data=page.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csGRAY).tobytes('png')
    result=subprocess.run(['tesseract','stdin','stdout','--psm','3','tsv'],
        input=data,capture_output=True,check=True,timeout=100,
        env={**os.environ, 'OMP_THREAD_LIMIT':'1'})
    return 'ocr',*ocr_lines(result.stdout.decode('utf-8','replace'))


def analyse(day, method, lines, width, height):
    stamps=[(x,m[1]) for x,y,s in lines if y<height*.15 and (m:=STAMP.search(s))]
    if stamps and all(d!=day for x,d in stamps):
        raise ValueError('Edition date mismatch')
    if width>height*.85:
        if not stamps:
            raise ValueError('Check spread manually. A1 marker missing')
        right=next(x for x,d in stamps if d==day)>=width/2
        lines=[line for line in lines if (line[0]>=width/2)==right]
    if sum(len(t) for _,_,t in lines)<80:
        raise ValueError('Insufficient text to classify')
    hits=[]
    for n,(x,y,line) in enumerate(lines):
        # Catch wrapped words and phrases only across adjacent aligned lines.
        if n+1<len(lines):
            l,t,following=lines[n+1]
            if abs(l-x)<width*.06 and 0<t-y<height*.022:
                joined=line[:-1]+following if line.endswith('-') else line+' '+following
                if any(m.start()<len(line)<m.end() for m in PATTERN.finditer(joined)):
                    line=joined
        match=PATTERN.search(OMIT.sub(lambda m:" "*len(m[0]),line))
        if match:
            # Photo headings can lack astronomy terms. Include a nearby short
            # line in the private review file, never as an automatic title.
            above=''
            if n:
                left,top,previous=lines[n-1]
                if 0<y-top<height*.035 and abs(left-x)<width*.18 and len(previous)<90:
                    above=previous
            hits.append({'term':match[0],'above':above,'x':round(x/width,3),'y':round(y/height,3),
                         'excerpt':line[max(0,match.start()-55):match.end()+65]})
    return dict(date=day,method=method,stamp=bool(stamps),hits=hits)


def inspect(day,source,cache):
    output=cache/(day+'.json')
    remote=source is None
    prior=json.loads(output.read_text()) if output.exists() else {}
    if prior.get('version')==VERSION and remote and prior.get('remote'):
        return prior
    if remote:
        url='https://static01.nyt.com/images/'+day.replace('-','/')+'/nytfrontpage/scan.pdf'
        time.sleep(2)
        with urlopen(url,timeout=35) as response:
            data=response.read(40_000_001)
        if len(data)>40_000_000 or not data.startswith(b'%PDF-'):
            raise ValueError('Oversized or invalid PDF')
    else:
        data=source.read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    if prior.get('version')==VERSION and prior.get('sha256')==digest:
        return prior
    record=analyse(day,*read_page(data))
    record.update(version=VERSION,sha256=digest,remote=remote)
    tmp=output.with_suffix('.tmp')
    tmp.write_text(json.dumps(record,ensure_ascii=False))
    tmp.replace(output)
    return record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files',nargs='*',type=Path)
    parser.add_argument('--fetch',nargs=2,type=date.fromisoformat,metavar=('FROM','TO'))
    parser.add_argument('--cache',required=True,type=Path)
    args=parser.parse_args()
    if bool(args.files)==bool(args.fetch):
        parser.error('Give dated files or --fetch FROM TO')
    jobs=[]
    if args.fetch:
        start,end=args.fetch
        if start>end or end>date.today():
            parser.error('Invalid date range')
        jobs=[((start+timedelta(days=i)).isoformat(),None) for i in range((end-start).days+1)]
    for path in args.files:
        m=re.search(r'(\d{4})[-_/]?(\d\d)[-_/]?(\d\d)(?!\d)',str(path))
        if not m:
            parser.error('Expected a dated file or parent folder for '+str(path))
        jobs.append((date.fromisoformat('-'.join(m.groups())).isoformat(),path))
    args.cache.mkdir(parents=True,exist_ok=True)
    problems=0
    for day,path in jobs:
        try:
            record=inspect(day,path,args.cache)
            print(day,record['method'],len(record['hits']),'hits',flush=True)
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
            problems+=1
            print(day,'FAILED',e,flush=True)
            if not path and isinstance(e,URLError) and getattr(e,'code',None)!=404:
                break
    return int(problems>0)


if __name__=='__main__':
    raise SystemExit(main())
