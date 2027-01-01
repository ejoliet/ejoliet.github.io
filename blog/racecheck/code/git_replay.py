"""Replay the max-queue witness by publishing synthetic artifacts into local Git repositories."""

import json
import os
import subprocess
import tempfile
from pathlib import Path


def git(folder, *args):
    env = dict(
        os.environ,
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_ALLOW_PROTOCOL="file",
        GIT_TERMINAL_PROMPT="0",
    )
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(key, None)
    return subprocess.run(
        [
            "git",
            "-c",
            "user.name=RaceCheck",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "core.hooksPath=/dev/null",
            *args,
        ],
        env=env,
        cwd=folder,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def replay(folder, order, guard):
    folder.mkdir()
    remote = folder / "target.git"
    git(folder, "init", "--bare", "--initial-branch=pages", str(remote))
    git(
        folder,
        "--git-dir",
        str(remote),
        "config",
        "receive.denyNonFastForwards",
        "true",
    )
    events = []
    for artifact in order:
        # Model a publisher that reads the current publishing branch *after* building.
        work = folder / artifact
        git(folder, "clone", str(remote), str(work))
        page = work / "index.html"
        current = page.read_text() if page.exists() else "-"
        if guard and current > artifact:
            events.append(f"skip {artifact} (already {current})")
            continue
        page.write_text(artifact)
        git(work, "add", "index.html")
        git(work, "commit", "-m", f"publish {artifact}")
        git(work, "push", "origin", "HEAD:pages")
        events.append(f"publish {artifact}")
    final = git(folder, "--git-dir", str(remote), "show", "refs/heads/pages:index.html")
    return dict(events=events, final=final)


def main():
    reports = json.loads(Path("results/models.json").read_text())
    trace = next(r for r in reports if r["policy"] == "max")["trace"]
    order = [step.split()[1] for step in trace if step.startswith("finish ")]
    with tempfile.TemporaryDirectory() as d:
        result = {
            name: replay(Path(d) / name, order, guard)
            for name, guard in [("normal", False), ("guarded", True)]
        }
    assert result["normal"]["final"] != "C" and result["guarded"]["final"] == "C"
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
