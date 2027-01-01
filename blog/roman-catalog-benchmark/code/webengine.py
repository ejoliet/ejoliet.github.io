"""Local Chromium worker. Serve only the runtime, grant one file via a file picker."""

import hashlib
import os, shutil, threading, subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from contextlib import contextmanager
from playwright.sync_api import sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def start():
    assets = Path("cache/assets")
    assets.mkdir(exist_ok=True)
    for f in ["duckdb-browser-mvp.worker.js", "duckdb-mvp.wasm"]:
        shutil.copyfile(Path("node_modules/@duckdb/duckdb-wasm/dist") / f, assets / f)
    subprocess.run(
        [
            "node_modules/.bin/esbuild",
            "browser.js",
            "--bundle",
            "--outfile=cache/assets/client.js",
        ],
        check=True,
    )
    (assets / "index.html").write_text(
        '<input type=file><script src="client.js"></script>'
    )
    # Cache the official signed extension outside the timed region.
    url = "https://extensions.duckdb.org/v1.4.3/wasm_mvp/parquet.duckdb_extension.wasm"
    ext = assets / "parquet-1.4.3.wasm"
    if not ext.exists():
        subprocess.run(
            ["curl", "-fLsS", "--max-time", "90", url, "-o", str(ext)], check=True
        )
    if (
        hashlib.sha256(ext.read_bytes()).hexdigest()
        != "0785c6c95d003eff4faa7b3b4b660f02c9c92f6d68d135ddf330d42e3a650600"
    ):
        raise ValueError("Unexpected Parquet extension digest")
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(Quiet, directory=str(assets))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            page = browser.new_page()
            page.on("pageerror", lambda err: print(str(err)[:250]))
            page.on(
                "console",
                lambda msg: (
                    print(msg.text[:300], flush=True) if msg.type == "error" else None
                ),
            )
            page.route(
                url,
                lambda route: route.fulfill(
                    path=ext,
                    content_type="application/wasm",
                    headers={"Access-Control-Allow-Origin": "*"},
                ),
            )
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.locator("input").set_input_files("cache/sample.parquet")
            version = page.evaluate("openDB()")
            yield (
                page,
                dict(chromium=browser.version, duckdb=version[0], threads=version[1]),
            )
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
