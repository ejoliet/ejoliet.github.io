import unittest
from unittest.mock import patch
from readmerace import (
    documented,
    inspect,
    matches,
    parse,
    snippets,
    measure,
    fences,
    run,
)


class Selection(unittest.TestCase):
    def test_named(self):
        plan = inspect(
            ["pip install uv", "$ python3 -m pip install -U 'Foo_bar[cli]==1.0' # hi"],
            "org/foo-bar",
        )
        self.assertEqual(plan["packages"], ["Foo_bar[cli]==1.0"])
        self.assertEqual(plan["block"], 2)
        self.assertTrue(matches(plan, "org/foo.bar"))

    def test_unsafe(self):
        for spec in [
            "$(id)",
            "--index-url https://x.org bad",
            "x; echo foo",
            "x && foo",
            "-r x.txt",
            "-e .",
            "/tmp/a",
            "https://test/a.whl",
            "../x",
            "x | cat",
            "git+https://x",
            "x\\y",
            "'partial",
            "x\npwd",
        ]:
            with self.subTest(spec=spec):
                self.assertIsNone(parse("pip install " + spec))
        with self.assertRaises(ValueError):
            run({"packages": ["--help"]})

    def test_fallback(self):
        self.assertEqual(
            inspect(
                ["pip install -r requirements.txt", "pip install rich"], "org/test"
            )["packages"],
            ["rich"],
        )

    def test_doc(self):
        self.assertEqual(
            documented(["from example_one.foo import x"], "o/example-one"),
            "example_one",
        )
        self.assertIsNone(documented(["import os"], "o/myproject"))

    def test_html(self):
        self.assertEqual(
            snippets(
                'data-snippet-clipboard-copy-content="pip install &quot;x&gt;=5&quot;"'
            ),
            ['pip install "x>=5"'],
        )

    def test_fences(self):
        self.assertEqual(
            fences("pip install bad\n~~~py\npip install x\n~~~"), ["pip install x\n"]
        )

    def test_no_run(self):
        with patch("readmerace.run") as execute:
            self.assertEqual(
                measure("a/b", ["sudo apt install x"], 1, "python")["status"],
                "unsupported",
            )
            execute.assert_not_called()

    def test_replays(self):
        with patch(
            "readmerace.run",
            side_effect=[
                dict(status="installed", versions=["1"], count=1),
                dict(status="timeout"),
            ],
        ):
            record = measure("x/y", ["pip install y"], 1, "python", repeats=3)
            self.assertEqual(record["trials"], [])
            self.assertEqual(record["replay_error"], "timeout")


if __name__ == "__main__":
    unittest.main()
