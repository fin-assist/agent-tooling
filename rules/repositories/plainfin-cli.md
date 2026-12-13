<!-- GitHub repository 1466483276 at c366c046cd556eb729c345794bfbf05a16dc5509 -->
# Instructions for code agents

## Preserve production

Deleting or replacing permanent production resources requires separate, explicit
authorization from the owner. A deploy, merge or independent test is not that
authorization. Never borrow cleanup for a temporary environment. The explicit
operator command `travel off` permits removal of the exact temporary
`travel_admin` SSH rule. Preserve the home rule and each other resource.
Check the saved plan and apply that same plan. Keep state locking enabled.

## Workflow

Read [README](README.md) before editing. The CLI reuses the Terraform roots and
canary mechanism from [fin-assist/infra](https://github.com/fin-assist/infra).
Production and stage deploy and rollback workflows live in each service
repository. CI for this repository builds and tests with synthetic inputs.
Never commit keys, production state, plans, or kubeconfig. Run tests with a
timeout and do not deploy, merge, or change repository protections without
explicit authorization from the owner.

Use topic branches from `main`. Write the PR title and description in Russian
and link the FIN issue. Once changes are pushed, send a single review request
on the current head. Request Claude only after its workflow exists on `main`.

```text
@codex @claude проведите ревью по Code Review Rules в AGENTS.md. Выберите профили
из docs/review-skills/README.md и прочитайте выбранные SKILL.md из текущего SHA.
Проверьте Security, Tests и совместимость. Замечания оставьте на русском inline
на изменённых строках. В сводке перечислите применённые навыки.
Не придирайтесь к стилю и выбору имён. Замечания к формулировкам в документации
и комментариях оставляйте, только если они неверно или неоднозначно описывают
поведение системы.
```

The Codex GitHub integration handles Codex reviews. Claude uses the
[default-branch workflow](.github/workflows/claude.yml) and the Claude GitHub App
with `CLAUDE_CODE_OAUTH_TOKEN`. Use a Codex-only request for the bootstrap PR
if Claude's workflow is absent from `main`. Avoid reviewer mentions in replies
and PR descriptions because they can start more reviews.

<!-- local-only -->

## Code Review Rules

Skip style nits and personal naming preferences. Comment on wording in docs
and code comments only when it misrepresents behavior or makes it ambiguous.

Read the [review skills catalog](docs/review-skills/README.md) before substantive
review. Select only the profiles that apply to the diff. Read their SKILL.md and
applicable references from the PR head. Compare changes to these instructions
or the skill catalog with the rules of the base revision. A missing profile
does not waive mandatory checks.

- **Security**. Trace cloud and Kubernetes identity, secrets, filesystem paths,
  process lifetime, and allowed Terraform effects. Review CI token scope,
  event origins, actor checks, and how privileged jobs handle PR input.
- **Tests**. Check successful transitions, no-ops, refusals before apply, and
  cancellation of local tunnels and commands. Use synthetic fixtures and
  existing CI results. PR review does not authorize production access.
- **Compatibility**. Preserve commands, flags, settings, fixed credential
  filenames, and failure semantics unless the FIN task changes them.

Keep repeated Go literals in constants at their owning layer. Report actionable
findings inline in Russian and name the profiles actually applied in the summary.
