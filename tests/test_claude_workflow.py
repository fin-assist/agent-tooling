"""Execute the actual read-only origin gate before any write-enabled review job."""
import json
import os
from pathlib import Path
import subprocess
import unittest

import yaml


WORKFLOW = Path(__file__).resolve().parents[1] / '.github/workflows/claude.yml'


@unittest.skipUnless(
    os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted",
    "Execute workflow JavaScript only on a disposable GitHub-hosted runner",
)
class ClaudeOriginTests(unittest.TestCase):
    def run_gate(self, payload, pull=None, failure=False, *, event=None, action=None,
                 body="@claude review", actor="reviewer", trigger="reviewer", permissions=None, attempt="1",
                 commit_id="b" * 40, author=None, user_type="User"):
        event = event or ("issue_comment" if "issue" in payload else "pull_request_review")
        is_review = event == "pull_request_review"
        request = {"body": body, "user": {"login": actor if author is None else author, "type": user_type}}
        if event != "issue_comment" and commit_id is not None:
            request["commit_id"] = commit_id
        payload = {
            "action": action or ("submitted" if is_review else "created"),
            "review" if is_review else "comment": request,
            **payload,
        }
        workflow = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        script = workflow['jobs']['review-origin']['steps'][0]['with']['script']
        harness = '''
const input = JSON.parse(process.argv[1]);
const outputs = {};
const calls = [];
process.env.GITHUB_TRIGGERING_ACTOR = input.trigger;
process.env.GITHUB_RUN_ATTEMPT = input.attempt;
const context = {actor: input.actor, eventName: input.event, repo: {owner: 'fin-assist', repo: 'go-ci'}, payload: input.payload};
const core = {setOutput: (key, value) => {outputs[key] = value;}};
const github = {rest: {repos: {getCollaboratorPermissionLevel: async args => {
  calls.push(args);
  const role = input.permissions[args.username];
  if (!role) throw new Error('Permission lookup failed');
  return {data: {permission: role}};
}}, pulls: {get: async args => {
  calls.push(args);
  if (input.failure) throw new Error('API denied');
  return {data: input.pull};
}}}};
(async () => {
  try {
    await (async () => {SCRIPT})();
    process.stdout.write(JSON.stringify({outputs, calls}));
  } catch (error) {
    process.stdout.write(JSON.stringify({outputs, calls, error: error.message}));
    process.exitCode = 1;
  }
})();
'''.replace('SCRIPT', script)
        result = subprocess.run(['node', '-e', harness, json.dumps({
            'payload': payload, 'pull': pull, 'failure': failure, 'event': event,
            'actor': actor, 'trigger': trigger, 'attempt': attempt,
            'permissions': {'reviewer': 'write'} if permissions is None else permissions,
        })], capture_output=True, text=True, env={'PATH': os.environ['PATH']}, check=False)
        return result.returncode, json.loads(result.stdout)

    @staticmethod
    def pull(head='fin-assist/go-ci', state='open', base='fin-assist/go-ci', sha='a' * 40):
        return {'state': state, 'head': {'sha': 'b' * 40, 'repo': {'full_name': head} if head else None},
                'base': {'ref': 'main', 'sha': sha, 'repo': {'full_name': base} if base else None}}

    @staticmethod
    def review_event():
        return {"pull_request": {"number": 6, "base": {"sha": "a" * 40}, "head": {"sha": "b" * 40}}}

    def test_same_repository_pr_is_allowed_for_all_pr_events(self):
        # issue_comment has no top-level pull_request; fetch its live PR separately.
        for payload in ({'issue': {'number': 6, 'pull_request': {'url': 'ignored'}}},
                        self.review_event()):
            with self.subTest(payload=payload):
                code, result = self.run_gate(payload, self.pull())
                self.assertEqual(code, 0, result)
                self.assertEqual(result['outputs'], {'allowed': 'true', 'attempt': '1', 'base_sha': 'a' * 40, 'head_sha': 'b' * 40})
                self.assertEqual(result['calls'], [
                    {'owner': 'fin-assist', 'repo': 'go-ci', 'username': 'reviewer'},
                    {'owner': 'fin-assist', 'repo': 'go-ci', 'pull_number': 6},
                ])

    def test_fork_pr_is_denied_even_if_comment_event_has_base_repo_permissions(self):
        for payload in ({'issue': {'number': 6, 'pull_request': {'url': 'ignored'}}},
                        self.review_event()):
            with self.subTest(payload=payload):
                code, result = self.run_gate(payload, self.pull(head='attacker/go-ci'))
                self.assertEqual(code, 0, result)
                self.assertEqual(result['outputs']['allowed'], 'false')

    def test_deleted_head_wrong_base_and_closed_pr_fail_closed(self):
        for pull in (self.pull(head=None), self.pull(base=None),
                     self.pull(base='other/go-ci'), self.pull(state='closed'),
                     self.pull(sha=None), self.pull(sha='main')):
            with self.subTest(pull=pull):
                code, result = self.run_gate(self.review_event(), pull)
                self.assertEqual(code, 0, result)
                self.assertEqual(result['outputs']['allowed'], 'false')

    def test_working_branches_cannot_supply_checkout_configuration(self):
        for ref in ('feature/other', 'main-copy', 'Main', None):
            pull = self.pull()
            pull["base"]["ref"] = ref
            code, result = self.run_gate(self.review_event(), pull)
            self.assertEqual(code, 0)
            self.assertEqual(result["outputs"], {"allowed": "false"})

    def test_standalone_issue_and_missing_pr_do_not_call_api(self):
        for payload in ({'issue': {'number': 6}}, {}):
            with self.subTest(payload=payload):
                code, result = self.run_gate(payload)
                self.assertEqual(code, 0, result)
                self.assertEqual(result, {'outputs': {'allowed': 'false'}, 'calls': []})

    def test_api_failure_cannot_enable_the_write_job(self):
        code, result = self.run_gate(self.review_event(), failure=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(result['outputs']['allowed'], 'false')

    def test_event_and_mention_required_before_api_calls(self):
        for event, action in (("issue_comment", "created"), ("pull_request_review_comment", "created"),
                              ("pull_request_review", "submitted")):
            payload = ({"issue": {"number": 6, "pull_request": {}}} if event == "issue_comment"
                       else self.review_event())
            for body, kind, expected in (("@Claude review", action, True), ("hello", action, False),
                                         ("@claude", "edited", False), (None, action, False)):
                with self.subTest(event=event, body=body, action=kind):
                    code, result = self.run_gate(payload, self.pull(), event=event, action=kind, body=body)
                    self.assertEqual(code, 0)
                    self.assertEqual(result["outputs"]["allowed"], str(expected).lower())
                    if not expected:
                        self.assertEqual(result["calls"], [])
        _, result = self.run_gate(self.review_event(), self.pull(), event="push")
        self.assertEqual(result["outputs"]["allowed"], "false")
        self.assertEqual(result["calls"], [])
        for kwargs in ({"author": "other"}, {"user_type": "Bot"}):
            code, result = self.run_gate(self.review_event(), self.pull(), **kwargs)
            self.assertEqual(code, 0)
            self.assertEqual(result, {"outputs": {"allowed": "false"}, "calls": []})

    def test_review_command_must_belong_to_the_current_head(self):
        for event in ("pull_request_review", "pull_request_review_comment"):
            for commit in ("c" * 40, None, ""):
                with self.subTest(event=event, commit=commit):
                    code, result = self.run_gate(self.review_event(), self.pull(), event=event, commit_id=commit)
                    self.assertEqual(code, 0)
                    self.assertEqual(result["outputs"], {"allowed": "false"})
                    self.assertEqual(result["calls"], [])

    def test_write_access_for_author_and_rerun_actor(self):
        payload = self.review_event()
        for author, trigger, allowed in (("read", "write", False), ("write", "read", False),
                                         ("admin", "write", True), ("none", "admin", False)):
            code, result = self.run_gate(payload, self.pull(), trigger="rerun",
                                         permissions={"reviewer": author, "rerun": trigger})
            self.assertEqual(code, 0)
            self.assertEqual(result["outputs"]["allowed"], str(allowed).lower())
            users = ["reviewer", "rerun"] if author == "write" or author == "admin" else ["reviewer"]
            self.assertEqual([call.get("username") for call in result["calls"]],
                             users + ([None] if allowed else []))
        code, result = self.run_gate(payload, self.pull(), permissions={})
        self.assertNotEqual(code, 0)
        self.assertEqual(result["outputs"], {"allowed": "false"})

    def test_changed_review_revision_fails_closed(self):
        for event in ("pull_request_review", "pull_request_review_comment"):
            for side in ("base", "head"):
                pull = self.pull()
                pull[side]["sha"] = "c" * 40
                code, result = self.run_gate(self.review_event(), pull, event=event)
                self.assertEqual(code, 0)
                self.assertEqual(result["calls"][-1]["pull_number"], 6)
                self.assertEqual(result["outputs"], {"allowed": "false"})

    def test_missing_event_sha_is_denied_for_both_review_events(self):
        for event in ("pull_request_review", "pull_request_review_comment"):
            for side in ("base", "head"):
                payload = self.review_event()
                del payload["pull_request"][side]["sha"]
                code, result = self.run_gate(payload, self.pull(), event=event)
                self.assertEqual(code, 0)
                self.assertEqual(result["outputs"], {"allowed": "false"})

    def test_gate_records_the_run_attempt(self):
        for attempt in ("1", "2"):
            code, result = self.run_gate(self.review_event(), self.pull(), attempt=attempt)
            self.assertEqual(code, 0)
            self.assertEqual(result["outputs"]["attempt"], attempt)


class ClaudeContractTests(unittest.TestCase):
    def test_only_the_current_attempt_can_authorize_the_write_job(self):
        workflow = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        jobs = workflow["jobs"]
        self.assertEqual(jobs["review-origin"]["outputs"]["attempt"], "${{ steps.origin.outputs.attempt }}")
        self.assertEqual(jobs["claude"]["if"], "needs.review-origin.outputs.allowed == 'true' && "
                         "needs.review-origin.outputs.attempt == github.run_attempt")

    def test_shared_contract_and_privileges(self):
        workflow = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(workflow["on"], {"workflow_call": {"secrets": {
            "CLAUDE_CODE_OAUTH_TOKEN": {"required": "true"},
        }}})
        self.assertEqual(workflow["permissions"], {})
        self.assertEqual(set(workflow["jobs"]), {"review-origin", "claude"})
        origin = workflow["jobs"]["review-origin"]
        self.assertEqual(origin["if"], "github.repository_owner == 'fin-assist'")
        self.assertNotIn("concurrency", workflow)
        self.assertNotIn("concurrency", origin)
        self.assertEqual(workflow["jobs"]["claude"]["concurrency"], {
            "group": "claude-${{ github.event.issue.number || github.event.pull_request.number }}",
            "queue": "max",
        })
        self.assertEqual(origin["outputs"]["head_sha"], "${{ steps.origin.outputs.head_sha }}")
        self.assertEqual(origin["permissions"], {"pull-requests": "read"})
        self.assertNotIn("secrets.", str(origin))
        gate, = origin["steps"]
        self.assertRegex(gate["uses"], r"^actions/github-script@[0-9a-f]{40}$")
        review = workflow["jobs"]["claude"]
        self.assertEqual(review["needs"], "review-origin")
        self.assertEqual(review["permissions"], {
            "contents": "write", "pull-requests": "write", "issues": "write",
            "id-token": "write", "actions": "read",
        })
        recheck, checkout, action = review["steps"]
        self.assertEqual(recheck, gate)
        for step in (checkout, action):
            self.assertEqual(step["if"], "steps.origin.outputs.allowed == 'true' && "
                             "steps.origin.outputs.base_sha == needs.review-origin.outputs.base_sha && "
                             "steps.origin.outputs.head_sha == needs.review-origin.outputs.head_sha")
        self.assertEqual(checkout["with"]["ref"], "${{ needs.review-origin.outputs.base_sha }}")
        self.assertEqual(origin["outputs"]["base_sha"], "${{ steps.origin.outputs.base_sha }}")
        self.assertEqual(origin["outputs"]["allowed"], "${{ steps.origin.outputs.allowed }}")
        self.assertRegex(checkout["uses"], r"^actions/checkout@[0-9a-f]{40}$")
        self.assertRegex(action["uses"], r"^anthropics/claude-code-action@[0-9a-f]{40}$")
        self.assertEqual(action["with"]["claude_code_oauth_token"], "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}")
        args = action["with"]["claude_args"]
        self.assertTrue(args.startswith('--model claude-opus-5-5 --effort high '
                                        '--allowedTools "mcp__github_inline_comment__create_inline_comment"'))
        self.assertIn("commit_id ${{ needs.review-origin.outputs.head_sha }}", args)
        self.assertIn("side RIGHT for inline findings on added lines only.", args)

    def test_documented_caller_matches_the_contract(self):
        readme = (WORKFLOW.parents[2] / "README.md").read_text()
        example = readme.split("## Claude Code", 1)[1].split("```yaml", 1)[1].split("```", 1)[0]
        caller = yaml.load(example, Loader=yaml.BaseLoader)
        self.assertEqual(caller["on"], {
            "issue_comment": {"types": ["created"]},
            "pull_request_review_comment": {"types": ["created"]},
            "pull_request_review": {"types": ["submitted"]},
        })
        self.assertEqual(caller["permissions"], {})
        self.assertNotIn("concurrency", caller)
        job, = caller["jobs"].values()
        self.assertEqual(job["if"], "contains(github.event.comment.body || github.event.review.body, '@claude')")
        self.assertEqual(job["uses"], "fin-assist/agent-tooling/.github/workflows/claude.yml@main")
        self.assertEqual(job["secrets"], {"CLAUDE_CODE_OAUTH_TOKEN": "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}"})
        workflow = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(job["permissions"], workflow["jobs"]["claude"]["permissions"])
