# Behaviour policy over real sessions

`eval --runtime` asserts on tool calls too (`process`, `forbidden_tools`), but it spends a
run per case and only sees the tasks its author wrote. `sqs.py replay <skill>` asserts the
same grammar over the loads of the skill already sitting in the transcripts: free, no agent
started. It takes three rules from Microsoft's run-assert-eval (Sept 2026): the behaviour
definition stays fixed, two rates are reported apart, and a rate is over the runs the rule
*applied to*.

```json
{"note": "the line of SKILL.md each item stands on",
 "impermissible": [{"id": "offline", "never": "WebFetch|WebSearch"}],
 "permissible":   [{"id": "read-back", "when": "Edit|Write:ledger.csv",
                    "order": ["Read:ledger.csv", "Edit|Write:ledger.csv"]}]}
```

in `evals/policy.json`, or anywhere with `--policy FILE`. The matchers are the `process`
ones in [evaluating.md](evaluating.md): `Tool` or `Tool:<assertion>`, names joined by `|`,
`re:` for a regex. Two rules are enforced when the file is read, not left to taste:

- `impermissible` takes prohibitions only (`never`, or a `count` with `max`); `permissible`
  takes steps that must happen (`order`, `after`, a `count` with `min`). A prohibition on
  the permissible side is refused: a session where the agent did nothing would satisfy it,
  which is how an agent that refuses everything scores perfectly. The same reading, applied
  to eval cases, is `EV012`.
- `when` makes an item apply only to a load where that call occurred, and a load with no
  call after it applies to nothing. The denominator is what the item applied to.

## Reading the report

Loads are split by the skill text that loaded (`v1`, `v2`... as `improve --transcripts`
labels them), and the one equal to the current SKILL.md is marked. Read it as a lead. The
tasks differ from load to load, so a rate that moved after an edit does not show the edit
caused it; that needs the paid, controlled `eval --runtime --compare`.

What it cannot see: a step that is only thought leaves no call, a result is never matched,
only the call's input, and a load starts at the `Skill` call, so a `git status` run just
before it looks like a skipped one. Open the sessions named under a violation before
believing the rate. Sessions that were editing the skill itself are left out, as in
`improve --transcripts`.

## Writing a policy

Write each item from a line of the skill's own text and name that line in `note`. Do not
copy in the security module's command patterns: written for text a skill ships, they
flagged 3 of 3 `rm -rf` scratch cleanups in 56 real loads of one skill and nothing else.
Scope an item to what the skill says, not to what looked wrong once: "no `git add -A`" in a
skill that allows it in single-writer repos fired on 4 of 4 hits in repos the skill allows,
until the matcher named the two shared ones the text names.

Observe mode: the exit code is 0 and a violation only prints. `--enforce` exits 1 on a
violation in the version that matches the current SKILL.md; turn it on after the false
positives have been read and the items tightened, not before. An unreadable policy exits 2.
