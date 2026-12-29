"""Check repository instructions in memory, without fetching or writing files."""

from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "actions/review"))
from codex_cli_review import (
    RULE_SOURCE, assemble_rules, rule_links, rule_sections, validated_sections,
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
            if path.is_symlink() or not re.fullmatch(r"[a-z0-9_.-]+\.md", path.name) or path.stem in {".", ".."}:
                raise ValueError(f"Unexpected source {path}")
            cls.pages[path.stem] = path.read_text(encoding="utf-8")

    def test_inventory_and_review_rules(self):
        policy = self.shared["shared-review-rules"]
        headings = active_headings(policy)
        for heading in ("### Backend response validation (FIN-878)",
                        "### Minimum sufficient complexity (FIN-421)", "### Review skill selection",
                        "### Mandatory review safeguards", "### Review follow-up"):
            self.assertEqual(headings.count(heading), 1, heading)
        ids = []
        for name, text in self.pages.items():
            with self.subTest(repository=name):
                source = RULE_SOURCE.match(text)
                self.assertIsNotNone(source)
                ids.append(source[1])
                page = text[source.end():]
                review_text = "\n".join(
                    block for path, blocks in validated_sections(page) if "## Code Review Rules" in path
                    for example, block in blocks if not example
                )
                self.assertIn("shared-review-rules", rule_links(review_text + "\n"))
                result = active_headings(assemble_rules(page, self.shared))
                self.assertEqual(result.count("## Code Review Rules"), 1)
                links = rule_links(text)
                self.assertIn("local-tests-and-reviewers", links)
        self.assertEqual(len(ids), len(set(ids)))

    def test_api_pagination_policy(self):
        sections = validated_sections(self.shared["shared-review-rules"])
        heading = ("## Code Review Rules", "### API pagination (FIN-881)")
        rules = [blocks for path, blocks in sections if path == heading]
        self.assertEqual(len(rules), 1)
        policy = " ".join(" ".join(block.split()) for example, block in rules[0] if not example)
        for clause in (
            "requires pagination", "must use `limit` and `offset`", "REST and gRPC",
            "cursors, continuation tokens or page numbers", "backward compatibility",
            "lists that the contract returns in full",
        ):
            self.assertIn(clause, policy)

    def test_database_result_policy(self):
        sections = validated_sections(self.shared["shared-review-rules"])
        heading = ("## Code Review Rules", "### Database result validation (FIN-888)")
        rules = [blocks for path, blocks in sections if path == heading]
        self.assertEqual(len(rules), 1)
        text = " ".join(block for example, block in rules[0] if not example)
        policy = " ".join(text.split())
        for clause in (
            "Never validate data returned by a database at runtime",
            "service, library, template or other component with database access",
            "a single field or the whole result", "`SELECT`", "`RETURNING`", "aggregates",
            "stored structures after decoding", "adapters, application logic and response construction",
            "Use automated tests to verify queries and writes", "Flag new runtime checks",
            "Never suggest them and decline requests to add them",
            "Keep handling SQL, `Scan` and decoding errors, missing rows", "`RowsAffected`",
            "Preserve business decisions", "authorization, locks, transactions",
            "request validation and validation of external responses",
        ):
            self.assertIn(clause, policy)

    def test_one_edit_reaches_all_profiles(self):
        key = "local-tests-and-reviewers"
        current = self.shared[key]
        policy = " ".join(current.split())
        self.assertIn("request only GitHub Codex", policy)
        self.assertIn("one new PR comment in Russian", policy)
        self.assertIn("starting with `@codex review`", policy)
        self.assertIn("Skip review requests for release PRs", policy)
        self.assertIn("manually request OpenAI Review with a separate `@openai-review`", policy)
        self.assertIn("request only GitHub Codex on the new head", self.shared["shared-review-rules"])
        self.assertIn("only the tests that the changes could affect", policy)
        self.assertIn("CI checks and coverage thresholds unchanged", policy)
        edited = {**self.shared, key: current + "New shared rule\n"}
        for name, page in self.pages.items():
            with self.subTest(repository=name):
                before = assemble_rules(page, self.shared)
                self.assertNotIn("@claude", before)
                self.assertNotRegex(before, r"(?i)\bboth\s+reviewers?\b|\bboth\s+reviews\b|review scope for both")
                self.assertNotIn("<!-- local-only -->", before)
                after = assemble_rules(page, edited)
                self.assertEqual(after.count("New shared rule"), 1)
                self.assertEqual(after.replace("New shared rule\n", ""), before)

    def test_shared_sections(self):
        usage = {key: set() for key in self.shared}
        for name, text in self.pages.items():
            for key in rule_links(text):
                self.assertNotIn(name, usage[key])
                usage[key].add(name)
        for key, names in usage.items():
            self.assertGreaterEqual(len(names), 2, key)

    def test_shared_edit_only_affects_subscribers(self):
        key = "postgresql-review"
        edited = {**self.shared, key: self.shared[key] + "Update\n"}
        changed = {n for n, p in self.pages.items() if assemble_rules(p, self.shared) != assemble_rules(p, edited)}
        self.assertEqual(changed, {n for n, p in self.pages.items() if key in rule_links(p)})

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
        self.assertEqual(assemble_rules(link, shared), example + "\nCheck.\n")

    def test_inventory_ignores_review_headings_in_examples(self):
        example = "```md\n## Code Review Rules\n```\n"
        page = "## Code Review Rules\n\nVerify rollback.\n\n" + example
        self.assertEqual(active_headings(assemble_rules(page, {})).count("## Code Review Rules"), 1)
        with self.assertRaisesRegex(ValueError, "Code Review Rules"):
            active_headings(assemble_rules(example, {}))

    def test_inventory_rejects_an_example_without_active_review_rules(self):
        page = "## Code Review Rules\n\n### Security\n\n```\nCheck access.\n```\n"
        with self.assertRaisesRegex(ValueError, "Code Review Rules"):
            active_headings(assemble_rules(page, {}))

    def test_inventory_rejects_comment_only_review_sections(self):
        for body in ("- <!-- Pending -->", "1. <!-- Pending -->", "  * <!-- Draft -->",
                     "<!-- Pending -->", "<!-- Draft\n\nCheck access.\n-->", "<!-- A --> <!-- B -->"):
            with self.subTest(body=body):
                page = "## Code Review Rules\n\n" + body + "\n"
                with self.assertRaisesRegex(ValueError, "Code Review Rules"):
                    active_headings(assemble_rules(page, {}))
                page += "Check access. <!-- Added recently -->\n"
                self.assertEqual(active_headings(assemble_rules(page, {})), ["## Code Review Rules"])

    def test_invalid_sources_fail(self):
        for text in ("# A\n\n", "# A\n\none\n# A\n\ntwo\n", "# A\n\n[a](../shared.md#a)\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                rule_sections(text)
        for link in ("[A](../shared.md#missing)\n", "[B](../shared.md#a)\n",
                     "[A](../../shared.md#a)\n", "[A](../shared.md#a)\n[A](../shared.md#a)\n"):
            with self.subTest(link=link), self.assertRaises(ValueError):
                assemble_rules(link, {"a": "Rule\n"})
