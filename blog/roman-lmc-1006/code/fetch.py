"""Retrieve the four WFI01 catalogs used to check actual sky overlap."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import shutil
import time

BASE = 'https://stpubdata.s3.amazonaws.com/roman/public/1006/L4/'
FILES = [f'r010060100{s}00100{block}001_0001_wfi01_{band}_cat.parquet'
         for s in [1, 2] for block, band in [(2, 'f062'), (7, 'f146')]]
CACHE = Path('.cache')


def retrieve(name):
    dest = CACHE / name
    if not dest.exists():
        temp = dest.with_suffix('.part')
        for attempt in range(3):
            try:
                with urlopen(BASE + name, timeout=60) as resp, temp.open('wb') as f:
                    shutil.copyfileobj(resp, f)
                with temp.open('rb') as f:
                    f.seek(-4, 2)
                    if f.read() != b'PAR1':
                        raise IOError('missing Parquet footer')
                temp.replace(dest)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
    with dest.open('rb') as f:
        import hashlib
        digest = hashlib.file_digest(f, sha256).hexdigest()
    print(name, dest.stat().st_size, digest, flush=True)
    return digest + '  ' + name


if __name__ == '__main__':
    CACHE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        manifest = '\n'.join(pool.map(retrieve, FILES)) + '\n'
    saved = Path('data/catalogs.sha256')
    if saved.exists() and saved.read_text() != manifest:
        raise ValueError('Changed input. Check the archive revision before reanalysis.')
    saved.write_text(manifest)
