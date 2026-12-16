# Checking printed front pages

An article's page field can point inside the paper even when a photograph runs on A1. The March 22, 2013 Planck article is on A10. Its front-page date was supplied by a reader. The printed date is separate from the March 21 online date.

## Find candidates

Run from the repository root with Python 3.10+, PyMuPDF 1.24+ and Tesseract 5 with English installed. Keep the cache outside the website.

```sh
python3 nyt/_index/scan.py --cache /tmp/nyt-review /path/to/dated/scans/*.pdf
python3 nyt/_index/scan.py --cache /tmp/nyt-review --fetch 2013-03-01 2013-03-31
```

The first form also accepts local PNGs and JPEGs. Use ISO dates in filenames or year/month/day directories. The second form tries the Times PDF archive for an inclusive range where access is available. It waits between requests and stops on access or rate-limit errors. A missing or unreadable issue is a failure, never a negative match. Rerun to resume. The scanner checks page one, uses embedded text when substantial, and otherwise runs OCR. It checks the A1 marker for spreads and records positions and short candidate excerpts in dated JSON files. Source hashes keep repeat runs from repeating OCR. Older dates may require a locally supplied scan.

Review the results against the printed page. A match may be a caption, a teaser, an article or an unrelated use of a word. An image with no identifying words can still be missed. Add confirmed matches to `scan-index.json` using a short descriptive title, existing topic and artwork key, searchable aliases and a kind of Photo, Brief or Story. The optional revision pins a [Newsy](https://github.com/wjziv/newsy) image. Omit it for Times PDFs. Keep reader reports in `photo-index.json`. The reader loads scans from their hosts on demand.

## Rebuild

```sh
python3 -B nyt/_index/refresh.py
python3 -B -m unittest discover -s nyt/_index
```

Review the changed index and test a date with `/nyt/#2013-03-22`. The separate Archive API import uses `refresh.py --fetch` and requires NYT_API_KEY. Neither scan matches nor reader reports advance the article import cutoff.

## Scan coverage in this release

The first review sampled 112 available front pages around space and astronomy events from April 2023 through August 2026. It identified 36 relevant dates, including 17 photo entries. This event-focused sample cannot estimate the percentage of all front pages that cover astronomy. The full calendar extends beyond the scanned sample. The photo filter also includes the two reader reports for Planck and Roman.
