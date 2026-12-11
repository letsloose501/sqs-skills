# Scout: how other people do it

Before a skill is written, and before a skill is reworked, find out how the same work is
already done elsewhere: what is installed on this machine, skill catalogs, repositories
and tools, research, video lessons and talks, courses and webinars, official docs and
engineering blogs. Learn the way a person new to a craft does: search, watch, read,
try, then keep what worked. A skill built from one person's idea of the work repeats
that person's blind spots; the scout pass is where somebody else's traps get found
before they become yours.

`sqs.py scout` keeps the ledger. The judgement is yours; the script refuses the
shortcuts a model takes when it does this from memory.

## When

- **Every new skill**: after the first real run (creating-a-skill.md, Step 1) and before
  the rules are written out of it. The run tells you what to look for.
- **Every rework**: before the edit, next to `sqs.py improve`.
- **On a schedule of staleness**: `sqs.py scout due --days 60` lists the skills nobody
  has compared with outside work for that long, or ever. Fields move; a skill checked
  against the state of the art once is checked against last year's.

## The pass

1. **Plan.** `sqs.py scout plan <skill> --topic "<the work, in the words people search
   with>"` prints every channel with a search ready to run. Run two or three topics:
   the task's name, the result's name, and the trap you hit last time. **Read the skill
   itself in full first**, every reference: a find is "new" only against what the skill
   already says. The first pass called a rule missing that sat in the skill's own
   references, because only `SKILL.md` files had been searched.
2. **Search every channel, and log every search**, the empty ones too:
   `sqs.py scout log <skill> --channel papers --query "..." --found 0`. An unlogged channel
   prints as `NOT SEARCHED`; a logged empty one prints its query, so "there is nothing"
   can be checked by whoever reads it. A narrow search that found nothing proves nothing
   about the subject.
3. **Add each find worth a look**: `sqs.py scout add <skill> --kind repo --url ... --title
   ... --read excerpt`. The `--read` level is honest: `unopened`, `excerpt` (a search
   snippet or a README skim), `abstract`, `full`.
4. **Read past the snippet** before tiering. Search summaries and blog retellings get the
   numbers and the mechanism wrong often enough that a tier built on them is a guess:
   open the paper, watch the video (transcript plus frames where the screen matters),
   read the repository's code, not its README. Many repositories at once can go to a
   reader subagent, but its report is not your reading: mark those finds `abstract`, and
   open yourself the one passage a tier S or A rests on. Space out calls to one site: a
   run of quick requests gets a bot check, and a block is waited out or reported, never
   worked around.
5. **Tier everything** with a reason: `sqs.py scout tier <skill> <id> B --why "..."`.

   | tier | means |
   |---|---|
   | S | tried, beats what the skill does now: adopt |
   | A | tried, adds one specific thing: adopt that part |
   | B | promising, not tried yet or too dear now: backlog |
   | C | the skill already covers it, or it is weaker: skip |
   | D | wrong, harmful, or its licence or terms rule it out: reject |

6. **Try the candidates on the skill's own task.** Take one real task the skill does
   (its last real run, or a prompt from `sqs.py cases <skill> --from-history`), do it the
   find's way in a scratch copy, and put the output beside the current skill's output on
   the same task. Only a tried find can be S or A: `--result` names what the try
   produced. Say how many tries the pass will take before starting them; a try that
   runs an agent spends the user's usage.
   - **Prefer a task whose right answer is already on disk**: an edit's cut list, an old
     brief, a past run's verdict. Then the try gives a number, not an opinion (rezhisser,
     12.12.2026: an `edl.json` with 11 known cuts scored both detectors).
   - **The try can fail the skill's own tool instead of the find.** That is a result: write
     it in the find's `--result` even when the find ends C, and fix the tool in the same
     landing (the same run showed `shot_lengths.py` calling 11 cuts «1 shot»).
   - **A weak source that contradicts the skill's own rule lands as a conflict to test**,
     not as a rule (marketolog: one creator's run against «one material, several first
     seconds»).
   - **Run the skill's current check on the same input as the find, planted defects
     included.** When the baseline catches every plant too, the plants prove only that the
     find works, not that it adds anything: judge it by what it finds that the baseline does
     not, and count only what two runs of it agree on (scenarist, 12.12.2026, one case: the
     viewer lens caught 3 of 3 plants like the grounding lens; grounding was kept for six gaps
     both of its runs named and no lens did).
   - **Strip what you wrote knowing the find from the blind input.** When you made the
     artifact under test after reading the find, your own notes about it (a warning, a
     count, a fix) already carry the find's verdict, and an agent given them confirms your
     wording, not the find. Give both methods only the part neither was written from (rolik,
     12.12.2026, one case: the passport's block 9 already named the long talking stretches,
     so the two blind runs got block 6 and the beat list only).
   - **A check script built from a find is tried on a known-good and a known-bad input
     before `keep`**, and the numbers quoted are the ones that script prints, not those of
     the prototype (its self-test first missed its own planted defect).
7. **Show the board**: `sqs.py scout show <skill>` prints the channel coverage, the tier
   table and the problems. That table, with the tried outputs side by side, is what the
   user sees before anything changes in the skill.
8. **Keep the best, where the next run reads it.** For each S and A:
   the rule it changes goes into the skill text, with the source cited at that rule;
   a finished output from the try goes into the skill's reference works; then, after
   that edit and not before, `sqs.py scout keep <skill> <id>`. `show` reports a kept find the skill never cites:
   saved where no run reads it is not saved.
9. **Close**: `sqs.py scout show <skill> --enforce` exits 0, and the edit goes through
   the usual `check` and routing steps.

## Channels, and what each is good for

| channel | kinds | what it gives | the trap |
|---|---|---|---|
| local | installed | the cheapest answer: it is already here | forgetting to look, then building it again |
| catalogs | skill, plugin, mcp | how others cut the same job into a skill | install counts are per pack and per call, not per person |
| repos | repo, tool | working code, real edge cases in issues | stars measure attention, not fit; read the licence |
| papers | paper | measured effects, failure modes | an abstract is not the result; check the numbers in the text |
| video | video, talk | the craft shown, what practitioners actually do | the title promises more than the hour holds; watch the part that matters |
| courses | course, webinar | a structured route and the exercises | a registration creates an account: ask the user each time, never type a password, and a public recording comes first |
| articles | article, docs, post, thread | the official contract, war stories | a retelling of a retelling; go to the primary page |

## Bad and good

- Bad: "Looked around, nobody does this better, keeping the skill as is." Good: "seven
  channels logged; papers searched twice (queries in the ledger), nothing on point;
  three repos tiered C with grounds; one video tried, tier A: its two-pass check caught
  the case our skill missed on its last real task."
- Bad: tier S for a repository with many stars and a convincing README. Good: tier B
  until the code was read and the skill's task was run its way; then S or A with the
  try's output named.
- Bad: the best finds written into a research note. Good: each kept find cited at the
  rule it changed inside the skill, and its output in the skill's reference works.

## Metrics

| Metric | Score 1 | Score 10 |
|---|---|---|
| Coverage | 1 = one web search | 10 = all seven channels logged, the empty ones with their queries |
| Depth | 1 = tiers from snippets, stars and install counts | 10 = every S and A read in full at the primary source |
| Tries | 1 = nothing tried | 10 = every S and A tried on a real task of the skill, beside the current output |
| Grounds | 1 = tiers with no reason | 10 = every tier has one sentence a reader could refute |
| Landing | 1 = kept finds live only in the ledger | 10 = every kept find cited in the skill at the rule it changed; `show` reports no problems |

## What the script cannot see

Whether a search was a good one, whether a tier is right, whether a try was fair. It
counts what was logged and refuses a tier with no reason, an S or A with no try, a
top tier judged on a snippet and a kept find the skill never cites. Everything else is
the reading you do.
