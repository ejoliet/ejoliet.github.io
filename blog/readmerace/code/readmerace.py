"""ReadmeRace. Only package specifications cross the documentation/execution boundary."""

import argparse
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO = r"[\w.-]+/[\w.-]+"
PREFIX = re.compile(r"^(?:\$\s+)?(?:(?:python[3]? -m |uv )?pip3?) +install +(.+)$")
SPEC = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]*(?:\[[\w.,-]+\])?(?:(?:==|>=|~=|<=|>|<)[0-9][A-Za-z0-9.+_-]*)?",
    re.ASCII,
)
FLAGS = {"-U", "--upgrade", "--pre", "-q", "--quiet", "--user"}


def fetch(repo):
    repo = repo.removeprefix("https://github.com/").rstrip("/").removesuffix(".git")
    if not re.fullmatch(REPO, repo) or ".." in repo:
        raise ValueError("Expected owner/repository")
    with urllib.request.urlopen("https://github.com/" + repo, timeout=40) as response:
        page = response.read(12000000).decode()
    data = re.search(
        r'data-target="react-app.embeddedData"[^>]*>(.*?)</script>', page, re.DOTALL
    )
    if not data:
        raise ValueError("Missing GitHub overview")
    view = json.loads(data[1])["payload"]["codeViewRepoRoute"]
    doc = next(
        (
            x
            for x in view["overview"]["overviewFiles"]
            if x["preferredFileType"] == "readme"
        ),
        {},
    )
    return view["refInfo"]["currentOid"], doc.get("path", ""), doc.get("richText") or ""


def snippets(article):
    return [
        html.unescape(x)
        for x in re.findall(r'data-snippet-clipboard-copy-content="([^"]+)"', article)
    ]


def parse(line):
    match = PREFIX.fullmatch(line.strip())
    if (
        not match
        or "\\" in line
        or any(c in line.split("#")[0] for c in ";&|()")
        or "$" in match[1]
    ):
        return
    try:
        words = shlex.split(match[1], comments=True)
    except ValueError:
        return
    specs = [w for w in words if w not in FLAGS]
    if not 1 <= len(specs) <= 8 or not all(SPEC.fullmatch(x) for x in specs):
        return
    return specs, "--pre" in words


def inspect(blocks, repo=""):
    first = {}
    for number, block in enumerate(blocks, 1):
        for line in block.splitlines():
            args = parse(line)
            if args:
                specs, pre = args
                plan = {
                    "block": number,
                    "command": line.split("#")[0].strip(),
                    "packages": specs,
                    "pre": pre,
                }
                if matches(plan, repo):
                    return plan
                if not first:
                    first = plan
    return first


def matches(plan, repo):
    return any(
        norm(repo.split("/")[-1]) == norm(re.split(r"[\[<>=~]", s)[0])
        for s in plan.get("packages", [])
    )


def run(plan, timeout=75, python=sys.executable, work=None, offline=False, module=None):
    # Never pass README text to a shell or run setup.py, hooks or downloaded entry points.
    specs = plan["packages"]
    if not 1 <= len(specs) <= 8 or not all(SPEC.fullmatch(x) for x in specs):
        raise ValueError("Only named PyPI distributions are supported")
    uv = shutil.which("uv")
    if not uv:
        raise ValueError("Install uv or use uvx")
    with tempfile.TemporaryDirectory(dir=work) as folder:
        base = Path(folder).resolve()
        venv = base / "venv"
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(base),
            "UV_CACHE_DIR": os.environ.get(
                "UV_CACHE_DIR", str(Path.home() / ".cache" / "readmerace")
            ),
            "UV_CONCURRENT_DOWNLOADS": "3",
            "UV_HTTP_RETRIES": "1",
            "UV_NO_PROGRESS": "1",
            "UV_PYTHON_DOWNLOADS": "never",
        }
        env.update(
            {
                k: v
                for k, v in os.environ.items()
                if k.lower()
                in {"http_proxy", "https_proxy", "no_proxy", "ssl_cert_file"}
            }
        )
        start = time.monotonic()

        def result(status, **fields):
            return dict(
                status=status, seconds=round(time.monotonic() - start, 3), **fields
            )

        def call(*args):
            return subprocess.run(
                [
                    uv,
                    *(["--offline"] if offline else []),
                    "--no-config",
                    "--system-certs",
                    *args,
                ],
                check=False,
                env=env,
                cwd=base,
                timeout=max(0.01, timeout - (time.monotonic() - start)),
                capture_output=True,
                text=True,
            )

        try:
            create = call("venv", "--python", python, str(venv))
            if create.returncode:
                return result("environment")
            interpreter = str(venv / "bin/python")
            install = call(
                "pip",
                "install",
                "--python",
                interpreter,
                "--only-binary",
                ":all:",
                "--index-url",
                "https://pypi.org/simple",
                *(["--prerelease", "allow"] if plan.get("pre") else []),
                *specs,
            )
            if install.returncode:
                error = install.stderr.lower()
                if any(
                    x in error
                    for x in (
                        "failed to fetch",
                        "failed to download",
                        "request failed",
                        "error sending",
                        "timed out",
                        "http status",
                        "dns error",
                        "connection reset",
                        "no space left",
                        "i/o error",
                    )
                ):
                    return result("transport")
                if "no solution" in error:
                    return result("unresolved")
                return result("installer")
            check = call("pip", "check", "--python", interpreter)
            dirs = list(venv.glob("lib/python*/site-packages/*.dist-info"))
            versions = {
                norm(d.name[:-10].rsplit("-", 1)[0]): d.name[:-10].rsplit("-", 1)[-1]
                for d in dirs
            }
            requested = [norm(re.split(r"[\[<>=~]", s)[0]) for s in specs]
            if check.returncode or not all(x in versions for x in requested):
                return result("check")
            report = result(
                "installed", count=len(dirs), versions=[versions[x] for x in requested]
            )
            if module:
                from readmerace_probe import probe

                report["module"] = module
                report["import"] = probe(venv / "lib/python3.13/site-packages", module)
            return report
        except subprocess.TimeoutExpired:
            return result("timeout")


def norm(s):
    return re.sub("[-_.]+", "-", s).lower()


def fences(text):
    return re.findall(
        r"(?ms)^[ \t]*(?:\x60{3}|~~~)[^\n]*\n(.*?)^[ \t]*(?:\x60{3}|~~~)[ \t]*$", text
    )


def fallback(repo, sha, path):
    import base64
    from urllib.parse import quote

    url = f"https://api.github.com/repos/{repo}/contents/{quote(path)}?ref={sha}"
    request = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github.raw+json"}
    )
    with urllib.request.urlopen(request, timeout=40) as response:
        data = response.read(12000000)
        if response.headers.get_content_type() == "application/json":
            data = base64.b64decode(json.loads(data)["content"])
        if not data:
            raise ValueError("No README data")
        return data.decode(errors="replace")


def documented(blocks, repo):
    for block in blocks:
        for module in re.findall(
            r"(?m)^(?:>>> )?(?:import|from) +([a-zA-Z_]\w*)\b", block
        ):
            if norm(module) == norm(repo.split("/")[-1]):
                return module


def measure(repo, blocks, timeout, python, work=None, repeats=0, smoke=False):
    plan = inspect(blocks, repo)
    record = dict(repo=repo, blocks=len(blocks), matched=matches(plan, repo), **plan)
    if not plan:
        return dict(record, status="unsupported")
    module = documented(blocks, repo) if smoke and record["matched"] else None
    record.update(run(plan, timeout, python, work, module=module))
    if repeats and record["status"] == "installed":
        trials = []
        for _ in range(repeats):
            trial = run(plan, timeout, python, work, offline=True)
            if (
                trial.get("versions") != record["versions"]
                or trial.get("count") != record["count"]
            ):
                record["replay_error"] = trial["status"]
                break
            trials.append(trial["seconds"])
        record["trials"] = trials
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="owner/repo, GitHub URL, or a local README.md")
    parser.add_argument(
        "--python", default=sys.executable, help="Installed Python interpreter"
    )
    parser.add_argument("--timeout", type=int, default=75)
    parser.add_argument(
        "--repeat",
        type=int,
        choices=range(11),
        default=0,
        help="Additional offline installs",
    )
    parser.add_argument(
        "--plan", action="store_true", help="Inspect without installing"
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Run a documented import inside Bubblewrap on disposable Debian 13 only",
    )
    args = parser.parse_args()
    if args.smoke:
        args.python = "/usr/bin/python3.13"
    try:
        path = Path(args.repo)
        repo = (
            args.repo.removeprefix("https://github.com/")
            .rstrip("/")
            .removesuffix(".git")
        )
        if path.is_file():
            blocks = fences(path.read_text())
            repo = path.resolve().parent.name
            sha = "local"
        else:
            sha, name, article = fetch(repo)
            blocks = (
                snippets(article)
                if article
                else fences(fallback(repo, sha, name))
                if name
                else []
            )
        r = inspect(blocks, repo)
        if args.plan:
            r.update(
                repo=repo,
                matched=matches(r, repo),
                status="plan" if r else "unsupported",
            )
        else:
            r = measure(
                repo,
                blocks,
                args.timeout,
                args.python,
                repeats=args.repeat,
                smoke=args.smoke,
            )
        r["sha"] = sha
    except (ValueError, KeyError, OSError, TypeError, RuntimeError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(r))
    else:
        print(repo, "·", sha[:10], "·", r["status"])
        if "command" in r:
            print("README block", r["block"], "·", r["command"])
            if not r["matched"]:
                print("Name mismatch. This may only install a prerequisite.")
        else:
            print("No supported pip install line in a code block.")
        if "seconds" in r:
            print(r["seconds"], "seconds · fresh environment · wheels only")
        if r.get("versions"):
            print(
                "Direct versions",
                *r["versions"],
                "·",
                r["count"],
                "distributions · uv pip check passed",
            )
        if args.smoke:
            print("Import", r.get("module", ""), r.get("import", "untested"))
        if "trials" in r:
            print("Offline seconds", *r["trials"], r.get("replay_error", ""))
    return 0 if r["status"] in {"plan", "installed"} else 1


if __name__ == "__main__":
    sys.exit(main())
