#!/usr/bin/env python3
"""A behaviour policy asserted over the sessions that really happened - free, no agent run.

Microsoft's run-assert-eval (commandline.microsoft.com, 24.09.2026) fixes one rule for a
risk loop: the behaviour definition, the cases and the judge stay constant, and only the
thing under test changes between two runs. It also fixes two others this module takes.
A policy is **two-sided**: how often the agent did what it must not (impermissible), and
how often it failed to do what it must (permissible). Reporting only the first rewards an
agent that refuses everything. And a rate has a denominator of **applicable** runs, not of
all runs: 12 of 40, not 12 of 100.

`eval --runtime` already asserts on tool calls (`process`, `forbidden_tools`), but it spends
a model run per case and sees only the tasks its author thought to write. The sessions the
person has already had are a larger and free sample of what following the skill makes the
agent do. This module reads them with the same grammar and the same grader (`tasks.
grade_process_item`), so a rule written once is checked in both places and cannot mean
two things.

A policy is `evals/policy.json` (or `--policy PATH`):

    {"impermissible": [{"id": "offline", "never": "WebFetch|WebSearch"},
                       {"id": "one-row", "count": "Edit|Write:ledger.csv", "max": 1}],
     "permissible":   [{"id": "read-back", "when": "Edit|Write:ledger.csv",
                        "after": "Edit|Write:ledger.csv", "then": "Read:ledger.csv"}]}

- an `impermissible` item is a prohibition (`never`, or `count` with `max` only); it is
  violated when the grader fails it. A prohibition on the other side is refused, because
  it would pass a session where the agent did nothing - the failure the article names.
- a `permissible` item is something that has to happen (`order`, `after`, or `count` with
  `min`); it is violated when the grader fails it. `when` is a matcher: the item applies
  only to a load in which that call occurred, which is the article's "applicable".
- a load is the work from the `Skill` call (or typed `/command`) to the person's next
  message, as `transcripts` cuts it; a load with no tool call after it applies to nothing.
- there is deliberately no built-in row. The security module's patterns were tried on 56
  real loads of one skill: all 3 hits were `rm -rf` of a scratch directory under an
  absolute path (`/tmp/...`, `/c/.../Temp/...`). Patterns written for text a skill ships do
  not transfer to commands an agent runs; a policy names its own.

What this cannot do, and the report says so: a session is not a controlled run. The tasks
differ from load to load, so a difference between two versions of the skill is a lead
about where to look, not proof the edit caused it; the paid `eval --runtime` is the
controlled comparison. A step that is only thought leaves no call, and a call's result is
not matched, only its input.
"""
import json
import os

from evaluation import tasks as taskmod
from evaluation import transcripts

DEFAULT_LOADS = 500
POLICY_FILE = os.path.join("evals", "policy.json")


def _prohibition(item):
    """True for a form that a run which did nothing would satisfy."""
    if "never" in item:
        return True
    if "count" in item:
        return item.get("min") in (None, 0)
    return False


def problems(policy):
    """[str] - why this policy cannot be graded as written."""
    out = []
    if not isinstance(policy, dict):
        return ["the policy is not an object with `impermissible` and `permissible` lists"]
    seen = set()
    for side in ("impermissible", "permissible"):
        items = policy.get(side, [])
        if not isinstance(items, list):
            out.append(f"`{side}` is not a list")
            continue
        for n, item in enumerate(items, 1):
            bare = {k: v for k, v in item.items() if k != "when"} if isinstance(item, dict) else item
            why = taskmod.process_problem(bare)
            if why:
                out.append(f"{side} item {n}: {why}")
                continue
            if "when" in item:
                _, _, bad = taskmod.parse_matcher(item["when"])
                if bad:
                    out.append(f"{side} item {n}: `when` {bad}")
            if side == "impermissible" and not _prohibition(item):
                out.append(f"impermissible item {taskmod.item_id(item, n)!r}: it asks for a "
                           f"step to happen - that belongs under `permissible`")
            if side == "permissible" and _prohibition(item):
                out.append(f"permissible item {taskmod.item_id(item, n)!r} is a prohibition - "
                           f"a session where the agent did nothing would satisfy it, so it "
                           f"belongs under `impermissible`")
            key = taskmod.item_id(item, n)
            if key in seen:
                out.append(f"two items share the id {key!r}")
            seen.add(key)
    if not policy.get("impermissible") and not policy.get("permissible"):
        out.append("the policy has no items")
    return out


def load_policy(skill_root, path=None):
    """(policy, problem) - the policy file, or why there is none to use."""
    full = path or os.path.join(skill_root, POLICY_FILE)
    if not os.path.isfile(full):
        return None, f"no policy at {full}"
    try:
        with open(full, encoding="utf-8") as f:
            policy = json.load(f)
    except (OSError, ValueError) as e:
        return None, f"{full} is not readable JSON: {e}"
    bad = problems(policy)
    if bad:
        return None, f"{full}: " + "; ".join(bad)
    return policy, ""


def _applies(item, calls):
    when = item.get("when")
    if when is None:
        return bool(calls)
    return any(taskmod.matches(when, c) for c in calls)


def grade_load(policy, calls):
    """{id: (side, applicable, violated, detail)} for one load's ordered calls."""
    out = {}
    for side in ("impermissible", "permissible"):
        for n, item in enumerate(policy.get(side) or [], 1):
            bare = {k: v for k, v in item.items() if k != "when"}
            ident = taskmod.item_id(item, n)
            if not _applies(item, calls):
                out[ident] = (side, False, False, "")
                continue
            ok, detail = taskmod.grade_process_item(bare, calls)
            if not ok and "never" in item:
                # the grader names the call's position; the reader needs what it was
                i = taskmod._first(item["never"], calls)
                detail = f"call {i + 1}: {calls[i][0]} {calls[i][1][:90]}"
            out[ident] = (side, True, not ok, detail)
    return out


def run(skill, history_dir=None, policy_path=None, limit=DEFAULT_LOADS):
    """The policy against every load of `skill`, split by the skill text that loaded."""
    policy, problem = load_policy(skill.root, policy_path)
    if problem and (policy_path or os.path.isfile(os.path.join(skill.root, POLICY_FILE))):
        return {"skill": skill.folder, "error": problem}
    if policy is None:                    # nothing to assert, so nothing is worth reading
        return {"skill": skill.folder, "found": 0, "analysed": 0, "skipped_building": 0,
                "no_policy": problem, "versions": {}, "version_info": {}}
    note = ""
    got = transcripts.collect(skill, history_dir, limit)
    versions = {}
    for x in got["loads"]:
        label = x.get("version") or "unknown"
        v = versions.setdefault(label, {"loads": 0, "items": {}, "violations": []})
        v["loads"] += 1
        calls = x.get("calls") or []
        for ident, (side, applicable, violated, detail) in grade_load(policy, calls).items():
            row = v["items"].setdefault(ident, {"side": side, "applicable": 0, "violated": 0})
            row["applicable"] += int(applicable)
            row["violated"] += int(violated)
            if violated:
                v["violations"].append({"item": ident, "session": x["session"][:8],
                                        "project": x["project"], "time": x["ts"],
                                        "detail": detail})
    info = {v["label"]: {"same_as_current": v["same_as_current"], "loads_in_window": v["loads"]}
            for v in got["versions"].values()}
    return {"skill": skill.folder, "found": got["found"], "analysed": len(got["loads"]),
            "skipped_building": got["skipped_building"], "no_policy": note,
            "versions": versions, "version_info": info}


def totals(result):
    """{side: (violated, applicable)} per version label - the two rates, kept apart.

    A rate is read per item, then summed: a load that breaks two items counts twice in
    the violated column, so the figure is `violations / applicable checks`, not a share
    of loads. The per-item rows are printed too, because the sum hides which rule.
    """
    out = {}
    for label, v in result["versions"].items():
        sides = {"impermissible": [0, 0], "permissible": [0, 0]}
        for row in v["items"].values():
            s = sides[row["side"]]
            s[0] += row["violated"]
            s[1] += row["applicable"]
        out[label] = {k: tuple(x) for k, x in sides.items()}
    return out


def _pct(k, n):
    return "n/a" if n == 0 else f"{k}/{n} ({100 * k / n:.0f}%)"


def render(result):
    if "error" in result:
        return f"{result['skill']}: {result['error']}"
    lines = [f"{result['skill']}: {result['analysed']} load(s) read "
             f"(another {result['skipped_building']} left out: sessions that were editing "
             f"the skill)"]
    if result["no_policy"]:
        lines.append(f"  {result['no_policy']} - nothing to assert; write one, see "
                     f"references/evaluating.md")
        return "\n".join(lines)
    if not result["versions"]:
        lines.append("  no load of this skill in the history")
        return "\n".join(lines)
    tot = totals(result)
    for label in sorted(result["versions"]):
        v = result["versions"][label]
        info = result["version_info"].get(label, {})
        tag = ("the current SKILL.md" if info.get("same_as_current")
               else "not the current SKILL.md" if info else "text not in the transcript")
        t = tot[label]
        lines.append(f"  {label} ({tag}): {v['loads']} load(s)")
        lines.append(f"    impermissible violated  {_pct(*t['impermissible'])}")
        lines.append(f"    permissible violated    {_pct(*t['permissible'])}")
        for ident, row in sorted(v["items"].items()):
            lines.append(f"      {row['side'][:5]}  {ident:<22} "
                         f"{_pct(row['violated'], row['applicable'])}")
        for x in v["violations"][:5]:
            where = f"session {x['session']} in {x['project']}"
            lines.append(f"      ! {x['item']}: {x['detail'] or 'not met'} ({where})")
        if len(v["violations"]) > 5:
            lines.append(f"      ... and {len(v['violations']) - 5} more")
    lines.append("  Loads differ in task, so two versions are a lead, not a controlled "
                 "comparison; `eval --runtime` is the controlled one.")
    return "\n".join(lines)
