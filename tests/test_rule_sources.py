"""Check repository instructions in memory, without fetching or writing files."""

from pathlib import Path
import re
import sys
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "actions/review"))
from codex_cli_review import (
    LOCAL_SECTION, RULE_SOURCE, assemble_rules, rule_links, rule_sections, validated_sections,
)

RULES = ROOT / "rules"


def active_headings(text):
    return [path[-1] for path, _ in validated_sections(text) if path]


class TestRuleSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = RULES / "repositories"
        path = RULES / "shared.md"
        if any(p.is_symlink() for p in (RULES, directory, path)):
            raise ValueError("Unexpected symlink in rule sources")
        cls.shared = rule_sections(path.read_text(encoding="utf-8"))
        cls.pages = {}
        for path in directory.iterdir():
            if path.is_symlink() or not re.fullmatch(r"[a-z0-9-]+\.md", path.name):
                raise ValueError(f"Unexpected source {path}")
            cls.pages[path.stem] = path.read_text(encoding="utf-8")

    def test_inventory_and_review_rules(self):
        skills = yaml.safe_load((ROOT / "skills/repositories.yml").read_text(encoding="utf-8"))
        ids = []
        for name, text in self.pages.items():
            with self.subTest(repository=name):
                source = RULE_SOURCE.match(text)
                self.assertIsNotNone(source)
                ids.append(source[1])
                result = active_headings(assemble_rules(text[source.end():], self.shared))
                self.assertEqual(result.count("## Code Review Rules"), 1)
                if name not in {"go-bff-template", "plainfin-cli", "renovate-actions"}:
                    self.assertEqual(result.count("### Skill selection before review (FIN-421)"), 1)
                    self.assertEqual(result.count("### Minimum sufficient complexity (FIN-421)"), 1)
        # The public Renovate source has no local review skill catalog.
        self.assertEqual(RULE_SOURCE.match(self.pages["renovate-actions"])[1], "1455499666")
        self.assertCountEqual(ids, [*skills["repositories"], "1455499666"])

    def test_workflow_admits_only_registered_sources_and_itself(self):
        workflow = yaml.load((ROOT / ".github/workflows/review.yml").read_text(), Loader=yaml.BaseLoader)
        expected = [RULE_SOURCE.match(text)[1] for text in self.pages.values()] + ["1493981490"]
        self.assertEqual(len(expected), len(set(expected)))
        for guard in (workflow["jobs"]["review"]["if"], workflow["concurrency"]["group"]):
            admitted = re.findall(r"github\.repository_id == '(\d+)'", guard)
            self.assertCountEqual(admitted, expected)

    def test_shared_sections(self):
        usage = {key: set() for key in self.shared}
        for name, text in self.pages.items():
            for key in rule_links(text):
                self.assertNotIn(name, usage[key])
                usage[key].add(name)
        for key, names in usage.items():
            self.assertGreaterEqual(len(names), 2, key)

    def test_shared_edit_only_affects_subscribers(self):
        key = "review-skill-selection"
        edited = {**self.shared, key: self.shared[key] + "Update\n"}
        changed = {n for n, p in self.pages.items() if assemble_rules(p, self.shared) != assemble_rules(p, edited)}
        self.assertEqual(changed, self.pages.keys() - {"go-bff-template", "plainfin-cli", "renovate-actions"})

    def test_heading_inside_shared_example_cannot_split_a_rule(self):
        for fence in ("```", "~~~~"):
            with self.subTest(fence=fence):
                body = f"Read the example.\n\n{fence}sh\n# Example\n\ntrue\n{fence}\n\nCheck rollback.\n"
                self.assertEqual(rule_sections("# One\n\n" + body + "\n# Two\n\nNext.\n"),
                                 {"one": body, "two": "Next.\n"})

    def test_indented_markers_do_not_open_or_close_examples(self):
        for indent in ("    ", "\t"):
            body = f"```sh\n{indent}```\n# Still code\n\ntrue\n   ```\n\nCheck rollback.\n"
            self.assertEqual(rule_sections("# One\n\n" + body), {"one": body})
            text = f"# One\n\n{indent}```\n\n# Two\n\nNext.\n"
            self.assertEqual(rule_sections(text)["two"], "Next.\n")

    def test_links_in_examples_are_neither_subscriptions_nor_nested_includes(self):
        link = "[One](../shared.md#one)\n"
        example = f"```md\n{link}```\n"
        self.assertEqual(rule_links(example), [])
        self.assertEqual(rule_links(example + link), ["one"])
        shared = rule_sections("# One\n\n" + example + "\nCheck.\n")
        self.assertEqual(assemble_rules(link + LOCAL_SECTION, shared), example + "\nCheck.\n" + LOCAL_SECTION)

    def test_inventory_ignores_review_headings_in_examples(self):
        example = "```md\n## Code Review Rules\n```\n"
        page = "## Code Review Rules\n\nVerify rollback.\n\n" + example + LOCAL_SECTION
        self.assertEqual(active_headings(assemble_rules(page, {})).count("## Code Review Rules"), 1)
        with self.assertRaisesRegex(ValueError, "Code Review Rules"):
            active_headings(assemble_rules(example + LOCAL_SECTION, {}))

    def test_inventory_rejects_an_example_without_active_review_rules(self):
        page = "## Code Review Rules\n\n### Security\n\n```\nCheck access.\n```\n" + LOCAL_SECTION
        with self.assertRaisesRegex(ValueError, "Code Review Rules"):
            active_headings(assemble_rules(page, {}))

    def test_inventory_rejects_comment_only_review_sections(self):
        for body in ("- <!-- Pending -->", "1. <!-- Pending -->", "  * <!-- Draft -->",
                     "<!-- Pending -->", "<!-- Draft\n\nCheck access.\n-->", "<!-- A --> <!-- B -->"):
            with self.subTest(body=body):
                page = "## Code Review Rules\n\n" + body + "\n" + LOCAL_SECTION
                with self.assertRaisesRegex(ValueError, "Code Review Rules"):
                    active_headings(assemble_rules(page, {}))
                page += "Check access. <!-- Added recently -->\n"
                self.assertEqual(active_headings(assemble_rules(page, {})), ["## Code Review Rules"])

    def test_invalid_sources_fail(self):
        for text in ("# A\n\n", "# A\n\none\n# A\n\ntwo\n", "# A\n\n[a](../shared.md#a)\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                rule_sections(text)
        for link in ("[A](../shared.md#missing)\n", "[B](../shared.md#a)\n",
                     "[A](../../shared.md#a)\n", LOCAL_SECTION):
            with self.subTest(link=link), self.assertRaises(ValueError):
                assemble_rules(link + LOCAL_SECTION, {"a": "Rule\n"})
