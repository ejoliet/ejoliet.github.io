"""Render the post with its instrumented period experiment for offline reading."""
from base64 import b64encode
import csv
import json
from pathlib import Path
from markdown_it import MarkdownIt

from cadence import OUT


def build():
    with (OUT/'pairs.csv').open() as f:
        pairs = list(csv.DictReader(f))
    lags = [[float(p['lag_s']) / 3600 for p in pairs if p['sweep'] == s] for s in ('1', '2')]
    a, b = Path('blog.md').read_text().split('<!-- explorer -->')
    md = MarkdownIt().enable('table')
    template = Path('post.html.in').read_text()
    html = template.replace('@@INTRO@@', md.render(a)).replace('@@END@@', md.render(b))
    image = b64encode((OUT/'cadence.png').read_bytes()).decode()
    html = html.replace('results/cadence.png', 'data:image/png;base64,' + image)
    html = html.replace('@@LAGS@@', json.dumps(lags))
    assert '@@' not in html
    Path('Roman-1006.html').write_text(html)


if __name__ == '__main__':
    build()
