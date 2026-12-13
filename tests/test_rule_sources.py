"""Reconstruct the public portion of each AGENTS.md in memory, offline."""

from hashlib import sha256
import json
from pathlib import Path
import re
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "rules"
LINK = re.compile(rb"(?m)^\[shared/([a-z0-9-]+/[a-z0-9-]+\.md)\]\(\.\./shared/\1\)\n")
LOCAL = b"<!-- local-only -->\n"


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate key in rules catalog")
    return result


def sources(folder, pattern):
    directory = RULES / folder
    if RULES.is_symlink() or directory.is_symlink():
        raise ValueError(f"Unexpected symlink in {directory}")
    files = {}
    for path in directory.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Unexpected symlink at {path}")
        if path.is_dir():
            continue
        name = path.relative_to(directory).as_posix()
        if not path.is_file() or not re.fullmatch(pattern, name):
            raise ValueError(f"Unexpected source {name}")
        files[name] = path.read_bytes()
    return files


def assemble(page, fragments):
    # Look up a single level of links in the inventory. Never open a link as a path.
    def include(match):
        key = match[1].decode("ascii")
        if key not in fragments:
            raise ValueError(f"Missing rule fragment {key}")
        return fragments[key]

    result = LINK.sub(include, page)
    if b"[shared/" in result or b"../shared/" in result:
        raise ValueError("Malformed or nested rule link")
    if result.splitlines(keepends=True).count(LOCAL) != 1:
        raise ValueError("Expected one local section")
    return result


class TestRuleSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = sources("repositories", r"[a-z0-9-]+\.md")
        cls.fragments = sources("shared", r"[a-z0-9-]+/[a-z0-9-]+\.md")

    def test_inventory_and_checksums(self):
        path = RULES / "repositories.json"
        self.assertFalse(path.is_symlink())
        catalog = json.loads(path.read_bytes(), object_pairs_hook=unique_keys)
        skills = yaml.safe_load((ROOT / "skills/repositories.yml").read_bytes())
        self.assertEqual(set(catalog), set(skills["repositories"]))
        self.assertCountEqual(self.pages.keys(), [v["repository"] + ".md" for v in catalog.values()])
        for repo_id, item in catalog.items():
            with self.subTest(repository=repo_id):
                self.assertEqual(set(item), {"repository", "revision", "sha256"})
                self.assertRegex(item["revision"], r"^[0-9a-f]{40}\Z")
                data = assemble(self.pages[item["repository"] + ".md"], self.fragments)
                self.assertIn("## Code Review Rules", data.decode("utf-8").splitlines())
                self.assertEqual(sha256(data).hexdigest(), item["sha256"])

    def test_shared_fragments(self):
        self.assertEqual(len(set(self.fragments.values())), len(self.fragments))
        references = {name: set(LINK.findall(page)) for name, page in self.pages.items()}
        for key, data in self.fragments.items():
            with self.subTest(fragment=key):
                self.assertTrue(data.strip() and data.endswith(b"\n"))
                self.assertNotIn(LOCAL, data)
                self.assertGreaterEqual(sum(key.encode() in refs for refs in references.values()), 2)

    def test_changes_and_rollback(self):
        def snapshot(pages, fragments):
            return {name: assemble(page, fragments) for name, page in pages.items()}

        original = snapshot(self.pages, self.fragments)
        key = "review/skill-selection.md"
        changed = snapshot(self.pages, {**self.fragments, key: self.fragments[key] + b"Update\n"})
        affected = {name for name, page in self.pages.items() if key.encode() in LINK.findall(page)}
        self.assertTrue(affected and affected < self.pages.keys())
        self.assertEqual({name for name in changed if changed[name] != original[name]}, affected)

        page = "go-grpc.md"
        changed = snapshot({**self.pages, page: self.pages[page] + b"Update\n"}, self.fragments)
        self.assertEqual({name for name in changed if changed[name] != original[name]}, {page})
        self.assertEqual(snapshot(self.pages, self.fragments), original)

    def test_incomplete_or_indirect_sources_fail(self):
        link = b"[shared/topic/a.md](../shared/topic/a.md)\n"
        for page, fragments in (
            (link + LOCAL, {}),
            (link + LOCAL, {"topic/a.md": link}),
            (link.replace(b"../shared/", b"../../") + LOCAL, {"topic/a.md": b"Rule\n"}),
            (b"No local section\n", {}),
            (LOCAL * 2, {}),
        ):
            with self.subTest(page=page), self.assertRaises(ValueError):
                assemble(page, fragments)
