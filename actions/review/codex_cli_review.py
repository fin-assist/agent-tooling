"""Review the requested pull request diff and publish validated GitHub review comments."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
from string import Formatter
import subprocess
import sys
from textwrap import indent


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_BRANCH = "refs/heads/main"
WORKFLOW_PATH = ".github/workflows/codex-cli-review.yml"
ORGANIZATION = "fin-assist"
ANDROID_OWNER_ID = "363424845"
ANDROID_REPOSITORY_ID = "1405910319"
OWNER_ID = 10077243
OWNER_LOGIN = "avtomon"
REVIEW_COMMAND = "@openai-review"
COMMAND_WHITESPACE = " \t\r\n"
COMMAND_PREFIX = re.compile(
    rf"{REVIEW_COMMAND}(?=\Z|[{re.escape(COMMAND_WHITESPACE)}])", re.IGNORECASE | re.ASCII
)
MAX_FOCUS_LENGTH = 2000
COMMENT_EDIT_QUERY = "query($id:ID!){node(id:$id){... on IssueComment {body lastEditedAt}}}"
RUNNER = Path.home() / ".local/share/plainfin/codex-review/current"
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
RULES_PATH = "AGENTS.md"
SHARED_RULES_PATH = "rules/shared.md"
REVIEW_POLICY = "shared-review-rules"
RELEASE_RULES_PATH = "docs/releasing.md"
MAX_BLOB_BYTES = 256_000
MAX_DIFF_LENGTH = 100_000
MAX_DISCUSSION_LENGTH = 16_000
MAX_COMMENT_PAGES = 3
MAX_EXCLUDED_LENGTH = 8_000
REVIEW_BOT = "github-actions[bot]"
REVIEW_MARKER = re.compile(
    r"^<!-- FIN-747 codex-cli-review [a-f0-9]{40} [a-f0-9]{40} ([a-f0-9]{40})"
    r"(?: [a-f0-9]{64})?(?: replies=[a-f0-9]{64})? -->"
)
CONTRACTS = "fin-assist/contracts"
GENERATED_ONLY = {
    "summary": "Ревью пропущено. Изменились только сгенерированные файлы Protobuf. Модель не вызывалась.",
    "findings": [],
}
MAX_FINDINGS = 12
MAX_TITLE_LENGTH = 250
MAX_DETAIL_LENGTH = 4_000
MAX_SUMMARY_LENGTH = 4_000
MAX_OUTPUT_BYTES = 32_000
SEVERITIES = ("P0", "P1", "P2", "P3")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
SHA = re.compile(r"[a-f0-9]{40}")

RULE_SOURCE = re.compile(r"<!-- GitHub repository ([1-9][0-9]*) at [0-9a-f]{40} -->\n")
RULE_LINK = re.compile(r"(?m)^ {0,3}\[([^\]\n]+)\]\(\.\./shared\.md#([a-z0-9-]+)\)[ \t]*\n")
LIST_ITEM = re.compile(r"^[ \t]*(?:[-+*]|[0-9]{1,9}[.)])(?:[ \t]+|$)")
PROFILE_URL = "https://raw.githubusercontent.com/fin-assist/agent-tooling/main/rules/repositories"

FINDING_PROPERTIES = {
    "path": {"type": "string"},
    "line": {"type": "integer"},
    "severity": {"type": "string", "enum": list(SEVERITIES)},
    "title": {"type": "string"},
    "detail": {"type": "string"},
}
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary", "findings"],
    "properties": {
        "summary": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": list(FINDING_PROPERTIES),
                "properties": FINDING_PROPERTIES,
            },
        },
    },
}


def repository():
    return os.environ["GITHUB_REPOSITORY"]


def github(endpoint, *, pages=False, payload=None):
    command = ["gh", "api", f"repos/{repository()}/{endpoint}"]
    if pages:
        command += ["--paginate", "--slurp", "-f", "per_page=100", "-X", "GET"]
    if payload is not None:
        command += ["-X", "POST", "--input", "-"]
    result = subprocess.run(
        command,
        input=json.dumps(payload) if payload is not None else None,
        stdout=subprocess.PIPE,
        text=True,
        check=True,
        timeout=60,
    )
    data = json.loads(result.stdout) if result.stdout else None
    return [item for page in data for item in page] if pages else data


def android_caller():
    return (os.environ.get("GITHUB_REPOSITORY_OWNER_ID") == ANDROID_OWNER_ID
            and os.environ.get("GITHUB_REPOSITORY_ID") == ANDROID_REPOSITORY_ID)


def workflow_event():
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if (
        (repo.split("/", 1)[0] != ORGANIZATION and not android_caller())
        or "/" not in repo
        or os.environ.get("GITHUB_EVENT_NAME") != "issue_comment"
        or os.environ.get("GITHUB_REF") != WORKFLOW_BRANCH
        or os.environ.get("GITHUB_REF_PROTECTED") != "true"
        or os.environ.get("GITHUB_WORKFLOW_REF") != f"{repo}/{WORKFLOW_PATH}@{WORKFLOW_BRANCH}"
        or os.environ.get("GITHUB_ACTOR_ID") != str(OWNER_ID)
        or os.environ.get("GITHUB_TRIGGERING_ACTOR") != OWNER_LOGIN
    ):
        raise ValueError("Unexpected GitHub repository, event, ref, or actor for Codex CLI review.")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    event_repo = event.get("repository", {})
    # GitHub also marks Enterprise-internal repositories as private.
    if android_caller() and (event_repo.get("private") is not True or event_repo.get("visibility") != "private"):
        raise ValueError("Android review requires a private repository.")
    if (event_repo.get("full_name") != repo or type(event_repo.get("id")) is not int
            or str(event_repo["id"]) != os.environ.get("GITHUB_REPOSITORY_ID")):
        raise ValueError("GitHub event names a different repository.")
    return event


def same_repository(pull):
    return all(
        (pull[side]["repo"] or {}).get("full_name") == repository() and SHA.fullmatch(pull[side]["sha"])
        for side in ("base", "head")
    )


def command_focus(body):
    if not isinstance(body, str):
        return None
    prefix = COMMAND_PREFIX.match(body)
    if prefix is None:
        return None
    return body[prefix.end():].strip(COMMAND_WHITESPACE)


def unedited_command(comment):
    if comment.get("updated_at") != comment["created_at"]:
        return False
    result = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={COMMENT_EDIT_QUERY}", "-f", f"id={comment['node_id']}"],
        stdout=subprocess.PIPE, text=True, check=True, timeout=60,
    )
    node = json.loads(result.stdout)["data"]["node"]
    return node == {"body": comment["body"], "lastEditedAt": None}


def requested_pr():
    event = workflow_event()
    issue = event["issue"]
    event_comment = event["comment"]
    number, comment_id = issue["number"], event_comment["id"]
    focus = command_focus(event_comment.get("body"))
    if (event["action"] != "created" or "pull_request" not in issue
            or focus is None
            or type(number) is not int or number < 1
            or type(comment_id) is not int or comment_id < 1):
        raise ValueError("The review command requires a pull request comment.")
    if len(focus) > MAX_FOCUS_LENGTH:
        raise ValueError(f"Review focus exceeds {MAX_FOCUS_LENGTH} characters.")
    comment = github(f"issues/comments/{comment_id}")
    if (comment["user"]["id"] != OWNER_ID
            or comment["issue_url"] != f"https://api.github.com/repos/{repository()}/issues/{number}"
            or comment["body"] != event_comment["body"]
            or not unedited_command(comment)):
        raise ValueError("The live comment is not an authorized Codex CLI review command.")
    pull = github(f"pulls/{number}")
    if pull["state"] != "open" or not same_repository(pull):
        raise ValueError("The review command requires an open pull request from this repository.")
    print(f"Review request from GitHub comment {comment['id']} on PR #{number}.", flush=True)
    return pull, focus


def same_revision(expected, current):
    return current["state"] == "open" and all(
        current[side]["sha"] == expected[side]["sha"] for side in ("base", "head")
    )


def added_lines(patch):
    line = None
    result = set()
    for entry in patch.split("\n"):
        hunk = HUNK.match(entry)
        if hunk:
            line = int(hunk[1])
        elif line is not None and entry.startswith(("+", " ")):
            if entry.startswith("+"):
                result.add(line)
            line += 1
    return result


def revision_texts(revision, paths):
    if not SHA.fullmatch(revision):
        raise ValueError("Invalid review materials SHA.")
    owner, name = repository().split("/", 1)
    fields = "\n".join(
        f"file{index}: object(expression: {json.dumps(f'{revision}:{path}')})"
        "{... on Blob { byteSize text }}"
        for index, path in enumerate(paths)
    )
    query = "query($owner:String!,$name:String!){repository(owner:$owner,name:$name){" + fields + "}}"
    result = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={query}", "-f", f"owner={owner}", "-f", f"name={name}"],
        check=True, stdout=subprocess.PIPE, text=True, timeout=60,
    )
    blobs = json.loads(result.stdout)["data"]["repository"]
    texts = {}
    for index, path in enumerate(paths):
        blob = blobs[f"file{index}"]
        if blob is None:
            continue
        if blob["byteSize"] > MAX_BLOB_BYTES or blob["text"] is None:
            raise ValueError(f"Review material cannot be read within the file size limit: {path}")
        texts[path] = blob["text"]
    return texts


def review_context(pull):
    base_sha = pull["base"]["sha"]
    base = revision_texts(base_sha, [RULES_PATH, RELEASE_RULES_PATH])
    rules = base.get(RULES_PATH, "")
    name = os.environ.get("GITHUB_REPOSITORY", "").partition("/")[2].lower()
    if rules.strip() == f"[AGENTS.md · Code Review Rules]({PROFILE_URL}/{name}.md)":
        # Never fetch a location from the caller. Resolve only the authenticated
        # repository's profile in the same revision as the trusted workflow.
        rules = repository_rules()
        if rules is None:
            raise ValueError("Missing linked repository profile.")
        validated_sections(rules)
    elif not has_review_instructions(instruction_sections(rules)):
        raise ValueError("The PR base has no readable Code Review Rules in AGENTS.md.")
    if release_rules := base.get(RELEASE_RULES_PATH):
        rules += f"\n\n# {RELEASE_RULES_PATH}\n{release_rules}"

    return rules


def generated_protobuf(path):
    return path.startswith("gen/go/") and path.endswith(".pb.go")


def review_files(files):
    if repository() != CONTRACTS:
        return files
    selected = []
    for file in files:
        path = file["filename"]
        generated = generated_protobuf(path)
        if file.get("status") == "renamed":
            previous = file.get("previous_filename")
            if not previous:
                raise ValueError("Missing original path for a renamed file.")
            if generated != generated_protobuf(previous):
                # Preserve both paths across the boundary, but only review a non-generated patch.
                file = {"filename": path} if generated else file
                selected.append(dict(file, previous_path=previous))
                continue
        if not generated:
            selected.append(file)
    return selected


def review_diff(files):
    entries = []
    for file in files:
        patch = file.get("patch", "")
        for prefix, field in (("+", "additions"), ("-", "deletions")):
            if field in file and sum(line.startswith(prefix) for line in patch.split("\n")) != file[field]:
                raise ValueError("GitHub did not provide a complete patch for the PR.")
        entry = {"path": file["filename"], "patch": patch}
        if "previous_path" in file:
            entry["previous_path"] = file["previous_path"]
        entries.append(entry)
    diff = json.dumps(entries, ensure_ascii=False)
    if len(diff) > MAX_DIFF_LENGTH:
        raise ValueError("Diff exceeds the Codex CLI review input limit.")
    return diff


def shared_sha():
    revision = os.environ.get("SHARED_SHA", "")
    if not SHA.fullmatch(revision):
        raise ValueError("Missing or invalid shared workflow SHA.")
    return revision


def required_text(path):
    try:
        source = ROOT.resolve() / path
        if source.resolve() != source or not source.is_file():
            raise ValueError(f"Missing or indirect shared source: {path}")
        text = source.read_text(encoding="utf-8").rstrip("\n")
    except (OSError, UnicodeError) as error:
        raise ValueError(f"Cannot read {path} in the shared action.") from error
    if not text.strip():
        raise ValueError(f"Empty shared source: {path}")
    return text


def markdown_parts(text):
    """Read visible lines and fenced examples without changing the original PR base."""
    lines = iter(text.replace("\r\n", "\n").replace("\r", "\n").splitlines(keepends=True))
    hidden = False
    for line in lines:
        opening = None if hidden else re.match(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if not opening or (opening[1][0] == "`" and "`" in opening[2]):
            if hidden or "<!--" in line:
                # A commented-out subscription must not load a shared section.
                visible = []
                for token in re.split(r"(`+[^`\n]*`+)", line):
                    if token.startswith("`") and not hidden:
                        visible.append(token)
                        continue
                    while token:
                        if hidden:
                            _, end, token = token.partition("-->")
                            hidden = not end
                        else:
                            before, start, token = token.partition("<!--")
                            visible.append(before)
                            hidden = bool(start)
                line = "".join(visible)
            if line:
                yield False, line
            continue
        marker = opening[1]
        closing = re.compile(r" {0,3}" + marker + marker[0] + r"*[ \t]*\n?")
        example = [line]
        for line in lines:
            example.append(line)
            if closing.fullmatch(line):
                break
        yield True, "".join(example)


def rule_sections(text, selected=None):
    """Validate all sections for CI, or just the ones selected by a caller."""
    if not text.startswith("# "):
        raise ValueError("Expected standalone shared rules")
    result = {}
    sections = []
    for example, part in markdown_parts(text):
        if not example and part.startswith("# "):
            lines = []
            sections.append((part[2:].rstrip("\n"), lines))
        else:
            lines.append((example, part))
    for title, lines in sections:
        key = title.lower().replace(" ", "-")
        if selected is not None and key not in selected:
            continue
        body = "".join(line for _, line in lines).rstrip("\n")
        if (not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key) or key in result
                or not body.startswith("\n") or not body.strip()
                or any(not code and "shared.md" in line for code, line in lines)):
            raise ValueError(f"Invalid, empty or duplicate section {title!r}")
        result[key] = body[1:] + "\n"
    return result


def rule_links(page):
    return [match[2] for code, line in markdown_parts(page)
            if not code and (match := RULE_LINK.fullmatch(line))]


def assemble_rules(page, shared):
    seen = set()
    parts = []
    list_indent = None
    for example, part in markdown_parts(page):
        # Only a surrounding list gives a standalone link's indentation meaning.
        if part.strip():
            first = part.partition("\n")[0].expandtabs(4)
            if list_indent is None or len(first) - len(first.lstrip(" ")) < list_indent:
                item = None if example else LIST_ITEM.match(first)
                list_indent = item.end() if item else None
        match = None if example else RULE_LINK.fullmatch(part)
        if match:
            title, key = match.groups()
            if key in seen or key not in shared or title.lower().replace(" ", "-") != key:
                raise ValueError(f"Invalid shared rule link {key!r}")
            seen.add(key)
            # The prompt includes the mandatory policy once, even without a profile.
            if key == REVIEW_POLICY:
                continue
            part = indent(shared[key], part.partition("[")[0]) if list_indent else shared[key]
        elif not example and "shared.md" in part:
            raise ValueError("Unresolved rule link")
        parts.append(part)
    return "".join(parts)


def repository_rules():
    """Look up optional additions for a caller already authorized by organization."""
    # Android owns its full AGENTS.md. Never load a same-named fin-assist profile.
    if android_caller():
        return None
    owner, _, name = repository().partition("/")
    if owner != ORGANIZATION or not re.fullmatch(r"[a-zA-Z0-9_.-]+", name) or name in {".", ".."}:
        raise ValueError("Invalid repository for central rules.")

    profiles = ROOT.resolve() / "rules/repositories"
    if profiles.resolve() != profiles or not profiles.is_dir():
        raise ValueError("Missing or indirect shared directory: rules/repositories")
    path = f"rules/repositories/{name.lower()}.md"
    # A broken symlink or unreadable file must not look like an absent profile.
    try:
        (ROOT / path).lstat()
    except FileNotFoundError:
        return None
    page = required_text(path) + "\n"
    source = RULE_SOURCE.match(page)
    if not source or source[1] != os.environ.get("GITHUB_REPOSITORY_ID"):
        raise ValueError(f"Missing or mismatched repository ID in {path}.")
    page = page[source.end():]
    selected = set(rule_links(page))
    shared = rule_sections(required_text(SHARED_RULES_PATH), selected) if selected else {}
    return assemble_rules(page, shared)


def instruction_sections(text):
    """Keep the heading hierarchy and separate ordinary paragraphs from examples."""
    headings, blocks, paragraph = {}, [], []

    def finish_paragraph():
        if paragraph:
            blocks.append((False, "".join(paragraph).rstrip("\n")))
            paragraph.clear()

    for example, part in markdown_parts(text):
        if example:
            finish_paragraph()
            blocks.append((True, part.rstrip("\n")))
        elif match := re.match(r"^(#{1,6}) ", part):
            finish_paragraph()
            yield tuple(headings.values()), blocks
            level = len(match[1])
            headings = {depth: title for depth, title in headings.items() if depth < level}
            headings[level] = part.rstrip()
            blocks = []
        elif not part.strip():
            finish_paragraph()
        else:
            # Keep each list item with its continuation lines.
            if LIST_ITEM.match(part):
                finish_paragraph()
            paragraph.append(part)
    finish_paragraph()
    yield tuple(headings.values()), blocks


def contextual_blocks(blocks):
    """Index each complete item once, independently of the order used for output."""
    lead = ()
    items = []
    owners = {}
    parts = {}
    examples = {}
    for i, (example, text) in enumerate(blocks):
        first_line = text.partition("\n")[0].expandtabs(4)
        indent = len(first_line) - len(first_line.lstrip(" "))
        while items and indent < items[-1][0]:
            items.pop()
        item = None if example else LIST_ITEM.match(first_line)
        if items and not item and not example:
            # Compare the parent with all continuations as a single unit.
            parts[items[-1][1]].append(i)
            continue

        parts[i] = [i]
        if item or items:
            owners[i] = lead + tuple((parent, len(parts[parent]), examples[parent])
                                     for _, parent in items)
            if item:
                items.append((item.end(), i))
                examples[i] = b""
            else:
                # A changed example (e.g. a branch filter) changes subsequent checks.
                parent = items[-1][1]
                examples[parent] = sha256(examples[parent] + text.encode()).digest()
        else:
            owners[i] = lead if example else ()
            if not example:
                lead = ((i, 1, b""),)
            elif lead:
                parent, offset, context = lead[0]
                lead = ((parent, offset, sha256(context + text.encode()).digest()),)

    complete = {i: (blocks[i][0], "\n\n".join(blocks[j][1] for j in indices))
                for i, indices in parts.items()}
    for i, parents in owners.items():
        scope = tuple((complete[parent], offset, context) for parent, offset, context in parents)
        required = {parent: parts[parent] for parent, _, _ in parents}
        required[i] = parts[i]
        yield (scope, complete[i]), required


def has_review_instructions(sections):
    return any(
        any(char.isalnum() for char in LIST_ITEM.sub("", text, count=1))
        for path, blocks in sections if "## Code Review Rules" in path
        for example, text in blocks if not example
    )


def validated_sections(central):
    """Apply the same review policy requirements during inventory checks and live review."""
    sections = list(instruction_sections(central))
    review_sections = sum(1 for path, _ in sections if path and path[-1] == "## Code Review Rules")
    if review_sections != 1 or not has_review_instructions(sections):
        raise ValueError("Missing, empty or duplicate central Code Review Rules.")
    return sections


def additional_rules(central, base):
    """Retain the complete base and add only missing blocks under the same headings."""
    existing = {}
    for path, blocks in instruction_sections(base):
        existing.setdefault(path, set()).update(key for key, _ in contextual_blocks(blocks))
    additions = []
    for path, blocks in validated_sections(central):
        original = existing.get(path, set())
        missing = {}
        for key, groups in contextual_blocks(blocks):
            if key not in original:
                missing.update(groups)
        if missing:
            positions = sorted(j for indices in missing.values() for j in indices)
            additions.append("\n\n".join([*path, *(blocks[i][1] for i in positions)]))
    return "\n\n".join(additions)


def excluded_patches(files):
    if repository() != CONTRACTS:
        return "[]"
    entries = []
    omitted = '{"remaining_paths_omitted": true}'
    remaining = MAX_EXCLUDED_LENGTH - len(omitted) - 2
    for file in files:
        if generated_protobuf(file["filename"]):
            entry = {k: file[k] for k in ("filename", "status", "previous_filename") if k in file}
            encoded = json.dumps(entry, ensure_ascii=False)
            remaining -= len(encoded) + 2
            if remaining < 0:
                entries.append(omitted)
                break
            entries.append(encoded)
    return "[" + ", ".join(entries) + "]"


def discussion_text(body, limit=None):
    text = body[:limit]
    while len(json.dumps(text, ensure_ascii=False)) > MAX_DISCUSSION_LENGTH // 3:
        text = text[:len(text) // 2]
    return text if text == body else text[:-1] + "…"


def discussion_context(pull):
    if pull.get("review_comments") == 0:
        return "[]", ""
    endpoint = f"pulls/{pull['number']}"
    try:
        revisions = {}
        for review in github(f"{endpoint}/reviews", pages=True):
            marker = REVIEW_MARKER.match(review.get("body") or "")
            if marker and (review.get("user") or {}).get("login") == REVIEW_BOT:
                revisions[review["id"]] = marker[1]
        if not revisions:
            return "[]", ""
        comments = {}
        for page in range(1, MAX_COMMENT_PAGES + 1):
            batch = github(f"{endpoint}/comments?sort=created&direction=desc&per_page=100&page={page}")
            comments.update((comment["id"], comment) for comment in batch)
            if len(batch) < 100:
                break
    except (subprocess.SubprocessError, OSError, ValueError):
        return "[]", "История ответов на замечания недоступна."

    threads = {}
    partial = len(comments) < pull["review_comments"] if "review_comments" in pull else len(batch) == 100
    for reply in comments.values():
        parent = reply.get("in_reply_to_id")
        if not parent:
            continue
        root = comments.get(parent)
        if not root:
            partial = True
            continue
        if (root.get("in_reply_to_id") or root["pull_request_review_id"] not in revisions
                or (root.get("user") or {}).get("login") != REVIEW_BOT):
            continue
        if root["id"] not in threads:
            finding = discussion_text(root["body"])
            partial |= finding != root["body"]
            threads[root["id"]] = {
                "revision": revisions[root["pull_request_review_id"]], "path": root["path"],
                "line": root.get("original_line") or root.get("line"), "finding": finding,
                "replies": [],
            }
        replies = threads[root["id"]]["replies"]
        body = discussion_text(reply["body"], MAX_DETAIL_LENGTH)
        partial |= body != reply["body"]
        replies.append({"id": reply["id"], "author": (reply.get("user") or {}).get("login"), "body": body})
        if len(json.dumps(list(threads.values()), ensure_ascii=False)) > MAX_DISCUSSION_LENGTH:
            replies.pop()
            if not replies:
                del threads[root["id"]]
            partial = True
            break
    warning = "История ответов на замечания передана частично." if partial else ""
    return json.dumps(list(threads.values()), ensure_ascii=False), warning


def source_prompt(pull, files, focus, rules, *, discussions="[]", excluded="[]", summary_limit=MAX_SUMMARY_LENGTH):
    try:
        sections = rule_sections(required_text(SHARED_RULES_PATH), {REVIEW_POLICY})
        shared = sections.get(REVIEW_POLICY, "").rstrip()
        validated_sections(shared)
    except ValueError as error:
        raise ValueError(f"Invalid review policy in {SHARED_RULES_PATH}: {error}") from error
    template = required_text("prompts/review.md")
    fields = {
        "repository": repository(), "number": pull["number"], "shared_sha": shared_sha(),
        "base_sha": pull["base"]["sha"], "head_sha": pull["head"]["sha"],
        "shared_rules": shared, "local_rules": rules, "diff": review_diff(files),
        "discussions": discussions, "excluded": excluded,
        "focus": json.dumps(focus, ensure_ascii=False), "max_findings": MAX_FINDINGS,
        "title_limit": MAX_TITLE_LENGTH, "detail_limit": MAX_DETAIL_LENGTH,
        "summary_limit": summary_limit,
    }
    names = {name for _, name, _, _ in Formatter().parse(template) if name is not None}
    if names != fields.keys():
        raise ValueError("Missing or unexpected fields in prompts/review.md.")
    central = repository_rules()
    if central is not None:
        extra = additional_rules(central, rules)
        if extra:
            fields["shared_rules"] += "\n\nAdditional central repository rules\n" + extra
    return template.format_map(fields) + "\n"


def result_evidence(pull, report, model, discussion_key=None):
    result = {"summary": report["summary"][:MAX_SUMMARY_LENGTH], "findings": []}
    evidence = {"shared": shared_sha(), "head": pull["head"]["sha"], "base": pull["base"]["sha"],
                "number": pull["number"], "model": model, "review": result}
    if discussion_key:
        evidence["discussion_key"] = discussion_key
    for finding in report["findings"][:MAX_FINDINGS]:
        result["findings"].append({
            **finding,
            "title": finding["title"][:MAX_TITLE_LENGTH],
            "detail": finding["detail"][:MAX_DETAIL_LENGTH],
        })
        if len(json.dumps(evidence, ensure_ascii=False).encode("utf-8")) > MAX_OUTPUT_BYTES:
            result["findings"].pop()
            break
    return json.dumps(evidence, ensure_ascii=False)


def review_settings():
    settings = json.loads(required_text("review.json"))
    if (not isinstance(settings, dict) or set(settings) != {"model", "model_reasoning_effort"}
            or not isinstance(settings["model"], str) or not MODEL_NAME.fullmatch(settings["model"])
            or settings["model_reasoning_effort"] not in ("none", "minimal", "low", "medium", "high", "xhigh")):
        raise ValueError("Invalid review.json settings.")
    return settings


def review(pull, output, focus=""):
    endpoint = f"pulls/{pull['number']}"
    files = github(f"{endpoint}/files", pages=True)
    if not same_revision(pull, github(endpoint)):
        raise ValueError("PR revision changed before review.")

    if pull.get("changed_files", len(files)) != len(files):
        raise ValueError("GitHub did not provide the complete PR file list.")
    selected = review_files(files)
    rules = review_context(pull)
    discussions, warning = discussion_context(pull) if selected else ("[]", "")
    if warning:
        print(f"::warning::{warning}", flush=True)
    prefix = warning + "\n\n" if warning else ""
    prompt = source_prompt(pull, selected, focus, rules, discussions=discussions,
                           excluded=excluded_patches(files), summary_limit=MAX_SUMMARY_LENGTH - len(prefix))
    settings = review_settings()
    print(f"Shared workflow {shared_sha()} base {pull['base']['sha']} head {pull['head']['sha']}", flush=True)
    if files and not selected:
        print(f"::notice::{GENERATED_ONLY['summary']}", flush=True)
        output.write_text(result_evidence(pull, GENERATED_ONLY, None), encoding="utf-8")
        return
    # Resolve once so an upgrade cannot mix the interpreter and script of two versions.
    root = RUNNER.resolve()
    process = subprocess.run(
        [root / "venv/bin/python", "-I", root / "runner.py"],
        input=json.dumps({"prompt": prompt, "schema": SCHEMA}), text=True,
        env={**{key: os.environ[key] for key in ("HOME", "PATH", "TMPDIR", "LANG") if key in os.environ},
             "PLAINFIN_REVIEW_CONFIG": json.dumps(settings)},
        stdout=subprocess.PIPE, check=True,
    )
    response = json.loads(process.stdout)
    model = response["model"]
    if (not isinstance(model, str) or not MODEL_NAME.fullmatch(model)
            or model != settings["model"]
            or response.get("model_reasoning_effort") != settings["model_reasoning_effort"]):
        raise ValueError("Invalid runner model.")
    print(f"Codex CLI via ChatGPT: {model}. Focus supplied: {bool(focus)}.", flush=True)
    report = response["review"]
    if prefix and report["summary"].strip():
        report["summary"] = prefix + report["summary"]
    key = sha256(discussions.encode()).hexdigest() if discussions != "[]" else None
    output.write_text(result_evidence(pull, report, model, key), encoding="utf-8")


def comment_text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("Invalid review comment text.")
    return value.strip().replace("@", "＠").replace("<!--", "&lt;!--")


def inline_comments(findings, files):
    if not isinstance(findings, list) or len(findings) > MAX_FINDINGS:
        raise ValueError("Invalid number of review findings.")
    lines = {file["filename"]: added_lines(file.get("patch", "")) for file in files}
    comments = []
    for finding in findings:
        path, line = finding["path"], finding["line"]
        severity = finding["severity"]
        if not isinstance(path, str) or type(line) is not int or line not in lines.get(path, set()):
            raise ValueError("Review finding does not target an added PR diff line.")
        if severity not in SEVERITIES:
            raise ValueError("Invalid finding severity.")
        title = comment_text(finding["title"], MAX_TITLE_LENGTH)
        detail = comment_text(finding["detail"], MAX_DETAIL_LENGTH)
        comments.append({"path": path, "line": line, "side": "RIGHT",
                         "body": f"[{severity}] {title}\n\n{detail}"})
    return comments


def publish(pull, result, focus=""):
    evidence = json.loads(result.read_text(encoding="utf-8"))
    head, base, number = pull["head"]["sha"], pull["base"]["sha"], pull["number"]
    model = evidence["model"]
    skipped = model is None and repository() == CONTRACTS and evidence["review"] == GENERATED_ONLY
    valid_model = isinstance(model, str) and MODEL_NAME.fullmatch(model)
    if (not (skipped or valid_model)
            or evidence.get("shared") != shared_sha()
            or (evidence["head"], evidence["base"], evidence["number"]) != (head, base, number)):
        raise ValueError("Review result belongs to a different revision or model.")
    endpoint = f"pulls/{number}"
    focus_key = f" {sha256(focus.encode('utf-8')).hexdigest()}" if focus else ""
    key = evidence.get("discussion_key")
    if key is not None and (not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{64}", key)):
        raise ValueError("Invalid discussion key.")
    replies = f" replies={key}" if key else ""
    marker = f"<!-- FIN-747 codex-cli-review {shared_sha()} {base} {head}{focus_key}{replies} -->"
    if any(
        (entry.get("user") or {}).get("login") == REVIEW_BOT and (entry["body"] or "").startswith(marker)
        for entry in github(f"{endpoint}/reviews", pages=True)
    ):
        print("This review is already published for the revision, focus and discussions.")
        return
    result = evidence["review"]
    files = github(f"{endpoint}/files", pages=True)
    selected = review_files(files)
    if skipped and (not files or selected or len(files) != pull["changed_files"]):
        raise ValueError("Cannot skip review of a non-generated or incomplete PR.")
    comments = inline_comments(result["findings"], selected)
    heading = "" if skipped else f"Ревью Codex CLI · {model}\n\n"
    body = f"{marker}\n\n{heading}{comment_text(result['summary'], MAX_SUMMARY_LENGTH)}"
    if not same_revision(pull, github(endpoint)):
        raise ValueError("PR revision changed before publication.")
    published = github(f"{endpoint}/reviews", payload={
        "commit_id": head, "event": "COMMENT", "body": body, "comments": comments,
    })
    print(f"Published {len(comments)} inline findings: {published['html_url']}")


if __name__ == "__main__":
    if sys.argv[1] == "review":
        pull, focus = requested_pr()
        review(pull, Path(sys.argv[2]), focus)
    elif sys.argv[1] == "publish":
        pull, focus = requested_pr()
        publish(pull, Path(sys.argv[2]), focus)
    else:
        raise ValueError("Unknown Codex CLI review operation.")
