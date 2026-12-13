"""Check repository instructions in memory, without fetching or writing files."""

from pathlib import Path
import re
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "rules"
SOURCE = re.compile(rb"<!-- GitHub repository ([1-9][0-9]*) at [0-9a-f]{40} -->\n")
LINK = re.compile(rb"(?m)^\[([^\]\n]+)\]\(\.\./shared\.md#([a-z0-9-]+)\)\n")
LOCAL = b"<!-- local-only -->\n"


def sections(text):
    """The level-one headings name the sections. All lower headings belong to the rules."""
    result = {}
    if not text.startswith(b"# ") or b"shared.md" in text:
        raise ValueError("Expected standalone shared rules")
    for block in re.split(rb"(?m)^# ", text)[1:]:
        title, _, body = block.partition(b"\n\n")
        key = title.lower().replace(b" ", b"-")
        if not re.fullmatch(rb"[a-z0-9]+(?:-[a-z0-9]+)*", key) or key in result or not body.strip():
            raise ValueError(f"Invalid, empty or duplicate section {title!r}")
        result[key] = body.rstrip(b"\n") + b"\n"
    return result


def assemble(page, shared):
    def include(match):
        title, key = match.groups()
        if key not in shared or title.lower().replace(b" ", b"-") != key:
            raise ValueError(f"Invalid shared rule link {key!r}")
        return shared[key]

    result = LINK.sub(include, page)
    if b"shared.md" in result or result.splitlines(keepends=True).count(LOCAL) != 1:
        raise ValueError("Unresolved rule link or missing/duplicate local section")
    return result


class TestRuleSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = RULES / "repositories"
        path = RULES / "shared.md"
        if any(p.is_symlink() for p in (RULES, directory, path)):
            raise ValueError("Unexpected symlink in rule sources")
        cls.shared = sections(path.read_bytes())
        cls.pages = {}
        for path in directory.iterdir():
            if path.is_symlink() or not re.fullmatch(r"[a-z0-9-]+\.md", path.name):
                raise ValueError(f"Unexpected source {path}")
            cls.pages[path.stem] = path.read_bytes()

    def test_inventory_and_review_rules(self):
        skills = yaml.safe_load((ROOT / "skills/repositories.yml").read_bytes())
        ids = []
        for name, text in self.pages.items():
            with self.subTest(repository=name):
                source = SOURCE.match(text)
                self.assertIsNotNone(source)
                ids.append(source[1].decode("ascii"))
                result = assemble(text[source.end():], self.shared).decode("utf-8").splitlines()
                self.assertEqual(result.count("## Code Review Rules"), 1)
                if name not in {"go-bff-template", "plainfin-cli"}:
                    self.assertEqual(result.count("### Skill selection before review (FIN-421)"), 1)
                    self.assertEqual(result.count("### Minimum sufficient complexity (FIN-421)"), 1)
        self.assertCountEqual(ids, skills["repositories"].keys())

    def test_shared_sections(self):
        usage = {key: set() for key in self.shared}
        for name, text in self.pages.items():
            for _, key in LINK.findall(text):
                self.assertNotIn(name, usage[key])
                usage[key].add(name)
        for key, names in usage.items():
            self.assertGreaterEqual(len(names), 2, key)

    def test_shared_edit_only_affects_subscribers(self):
        key = b"review-skill-selection"
        edited = {**self.shared, key: self.shared[key] + b"Update\n"}
        changed = {n for n, p in self.pages.items() if assemble(p, self.shared) != assemble(p, edited)}
        self.assertEqual(changed, self.pages.keys() - {"go-bff-template", "plainfin-cli"})

    def test_invalid_sources_fail(self):
        for text in (b"# A\n\n", b"# A\n\none\n# A\n\ntwo\n", b"# A\n\n[a](../shared.md#a)\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                sections(text)
        for link in (b"[A](../shared.md#missing)\n", b"[B](../shared.md#a)\n",
                     b"[A](../../shared.md#a)\n", LOCAL):
            with self.subTest(link=link), self.assertRaises(ValueError):
                assemble(link + LOCAL, {b"a": b"Rule\n"})
