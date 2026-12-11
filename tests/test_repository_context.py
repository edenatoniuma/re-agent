import hashlib
import json
import math
import subprocess
import tomllib
import unittest
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
CONFIG = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def is_context_file(path: Path) -> bool:
    if path == Path("README.md"):
        return False
    if path.suffix.lower() in {".md", ".markdown", ".mdc", ".rst", ".adoc"}:
        return True
    if path.name in {".cursorrules", ".windsurfrules", ".clinerules"}:
        return True
    parts = path.parts
    if any(parts[i : i + 2] == (".cursor", "rules") for i in range(len(parts) - 1)):
        return True
    return "skills" in parts and path.suffix.lower() == ".txt"


# The one project instruction that tells a fresh session where to find this check.
ROOT_INSTRUCTION_SHA256 = "a2a4a45b287cbf8eae950037d51c257234c2f976c89f6501d90b791fd18e34b2"


class RepositoryContextTests(unittest.TestCase):
    def test_context_has_matching_ablation_evidence(self):
        files = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=ROOT,
        )
        approvals = CONFIG.get("tool", {}).get("agent-context", {}).get("evidence", {})
        for name in files.decode().split("\0"):
            path = Path(name)
            if not is_context_file(path):
                continue
            source = ROOT / path
            with self.subTest(path=name):
                self.assertTrue(
                    source.resolve().is_relative_to(ROOT), "Context points outside the checkout"
                )
                if not source.exists():
                    continue
                content = source.read_bytes()
                if not content:
                    continue
                digest = hashlib.sha256(content).hexdigest()
                if name == "AGENTS.md" and digest == ROOT_INSTRUCTION_SHA256:
                    continue
                self.assertIn(
                    name,
                    approvals,
                    "Missing blind ablation evidence in tool.agent-context.evidence",
                )
                sources = approvals[name]
                plan = (ROOT / sources["preregistration"]).read_bytes()
                result = json.loads((ROOT / sources["scorecard"]).read_bytes())
                self.assertEqual(result["text_sha256"], digest)
                self.assertEqual(result["preregistration_sha256"], hashlib.sha256(plan).hexdigest())
                with_text, without_text = result["with_text"], result["without_text"]
                for scores in (with_text, without_text):
                    self.assertEqual(len(scores), 3)
                    self.assertTrue(
                        all(type(x) in (int, float) and math.isfinite(x) for x in scores)
                    )
                margin = json.loads(plan)["minimum_gain"]
                self.assertTrue(
                    type(margin) in (int, float) and math.isfinite(margin) and margin > 0
                )
                self.assertGreaterEqual(median(with_text) - median(without_text), margin)

    def test_readme_does_not_copy_console_script_declarations(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        scripts = CONFIG["project"].get("scripts", {})
        for line in readme.splitlines():
            if "=" not in line:
                continue
            try:
                declaration = tomllib.loads(line.strip().strip("`"))
            except tomllib.TOMLDecodeError:
                continue
            for command in scripts.keys() & declaration.keys():
                with self.subTest(command=command):
                    self.assertNotEqual(
                        scripts[command],
                        declaration[command],
                        "README repeats a pyproject.toml console script declaration",
                    )
