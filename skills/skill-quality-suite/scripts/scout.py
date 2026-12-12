#!/usr/bin/env python3
"""`sqs.py scout`: how other people do what a skill does, kept as a ledger.

Before a skill is written or reworked, look at how the same work is done elsewhere:
what is already installed, skill catalogs, repositories, papers, video lessons and
talks, courses and webinars, articles and official docs. Every find is tiered, the
good ones are tried on the skill's own task, and what wins goes into the skill.
The method is `references/scout.md`; this file is only the bookkeeping that a model
gets wrong when it does it from memory:

- a channel nobody searched is printed as NOT SEARCHED, never as "nothing there";
- a search that found nothing is kept with its query, so "nothing" can be checked;
- a tier needs a reason, and S or A need a tried result and a source read past the
  snippet;
- a kept find has to be cited somewhere in the skill, or it was saved where nobody reads;
- a find from the people channel names who the person is and what shows they do the
  work, and one or two people are not yet the craft: it asks for three;
- an edit made from the pass is scored before and after on the skill's own metrics, on
  one task, each score with its grounds, so the change is a number and not "it got better";
- `due` lists the skills nobody has compared with outside work for N days.

    sqs.py scout plan <skill> --topic "..."     the channels, with searches ready to run
    sqs.py scout log  <skill> --channel video --query "..." --found 3
    sqs.py scout add  <skill> --kind repo --url URL --title "..." [--read full]
    sqs.py scout add  <skill> --kind practitioner --url URL --title "..." --who "..."
    sqs.py scout tier <skill> ID S --why "..." [--result PATH_OR_NOTE] [--read full]
    sqs.py scout keep <skill> ID
    sqs.py scout before <skill> --task "..." --metric "Name=4: grounds" [--metric ...]
    sqs.py scout after  <skill> --metric "Name=7: grounds" [--metric ...]
    sqs.py scout delta  <skill> [--format json]
    sqs.py scout show <skill> [--format json] [--enforce]
    sqs.py scout due [--days 60]

Offline and standard library only: the searching is done by the agent with its own
tools; this records what was searched, found, tried and kept. The ledger lives in
`<skills dir>/.sqs/scout/<skill>.json` (or `--ledger-dir`, or $SQS_SCOUT_DIR).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote, quote_plus

TIERS = ("S", "A", "B", "C", "D")
TIER_MEANING = {
    "S": "tried, beats what the skill does now: adopt",
    "A": "tried, adds one specific thing: adopt that part",
    "B": "promising, not tried yet or too dear now: backlog",
    "C": "the skill already covers it, or it is weaker: skip",
    "D": "wrong, harmful, or its licence/terms rule it out: reject",
}
READ = ("full", "abstract", "excerpt", "unopened")
# kind -> channel. A channel is what the coverage line counts; a kind is what a find is.
CHANNELS = {
    "local": ("installed",),
    "catalogs": ("skill", "plugin", "mcp"),
    "repos": ("repo", "tool"),
    "papers": ("paper",),
    "video": ("video", "talk"),
    "courses": ("course", "webinar"),
    "articles": ("article", "docs", "post", "thread"),
    # People who do the work for a living, not tools built for it: their own account of
    # how they work (practitioner), what they argue about with peers (forum), an interview,
    # a project taken apart after the fact (case), a recording of the work being done
    # (stream). The question here is what a person does, skips and checks, not what a
    # tool can do.
    "people": ("practitioner", "forum", "interview", "case", "stream"),
}
KIND_TO_CHANNEL = {k: ch for ch, kinds in CHANNELS.items() for k in kinds}
# One person's habit is not the craft's method (memory: one track is not an artist's
# method). Below this many different people the people channel is a lead, not a finding.
MIN_PEOPLE = 3
# One judge scoring 1-10: the same picture got 8 from one judge and 5 from another
# (dizayn blind compare, 12.12.2026, seen once). A smaller gap is reported as noise.
NOISE = 3


def today():
    return os.environ.get("SQS_TODAY") or dt.date.today().isoformat()


def ledger_dir(skills_root, arg=None):
    if arg:
        return os.path.abspath(os.path.expanduser(arg))
    env = os.environ.get("SQS_SCOUT_DIR")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    return os.path.join(skills_root, ".sqs", "scout")


def load(path, skill):
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {"skill": skill, "passes": [], "searches": [], "items": []}


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def item(data, ident):
    for it in data["items"]:
        if it["id"] == ident:
            return it
    return None


def plan_lines(skill, topic, skills_root):
    t, q, qp = topic, quote(topic), quote_plus(topic)
    return [
        f"scout plan: {skill}  topic: {t}",
        "Search every channel, log each search (even an empty one) with `scout log`,",
        "add each find with `scout add`. Read past the snippet before you tier it.",
        "",
        "local      the skill itself first, every file: a gap is only real if it is not there:",
        f'           grep -ril "{t}" "{os.path.join(skills_root, skill)}"',
        "           then what already does this on this machine:",
        f'           grep -ril "{t}" "{skills_root}" ~/.claude/plugins --include=SKILL.md',
        "catalogs   skill catalogs and marketplaces:",
        f"           https://skills.sh/api/search?q={qp}&limit=100",
        f'           gh search code "{t}" --filename SKILL.md --limit 30',
        "repos      repositories and tools:",
        f'           gh search repos "{t}" --sort stars --limit 20',
        "papers     research:",
        f"           https://export.arxiv.org/api/query?search_query=all:{q}&max_results=20",
        f"           https://api.semanticscholar.org/graph/v1/paper/search?query={qp}"
        "&fields=title,year,citationCount,url&limit=20",
        "           (Semantic Scholar answers 429 without a key; arXiv wants single words with",
        "           AND, not phrases; a web search for the study usually finds more)",
        "video      lessons and talks (one search at a time; read them with the video tooling):",
        f'           yt-dlp "ytsearch15:{t}" --flat-playlist --print "%(id)s  %(view_count)s  %(title)s"',
        "courses    courses and webinars: a web search for the course or the recording.",
        "           Signing up creates an account and accepts terms: ask the user each time,",
        "           never type a password; a public recording comes before a registration.",
        "articles   official docs, engineering blogs, threads: a web search, then the page itself.",
        "people     how people who do this for a living actually work (not tools built for it):",
        "           what they do first, what they skip, what they check, how long it takes.",
        f'           yt-dlp "ytsearch15:how I {t} workflow" --flat-playlist --print "%(id)s  %(view_count)s  %(title)s"',
        f'           yt-dlp "ytsearch15:{t} process breakdown" (also: "day in the life", "behind the scenes")',
        f"           https://hn.algolia.com/api/v1/search?query={qp}&tags=story   (open API)",
        f"           https://api.stackexchange.com/2.3/search/advanced?q={q}&site=<site>&sort=votes",
        f'           web search: "{t}" site:reddit.com, and the craft\'s own forums and chats',
        "           (reddit.com and api.hh.ru answer 403 to a plain request, checked 12.12.2026:",
        "           a web search or the browser, not a script)",
        f'           in the user\'s language too: "как я {t}", habr.com, vc.ru, Telegram channels',
        "           Log who each person is: `scout add --who` names the work that shows they do",
        "           it (credits, portfolio, a job). Want three different people, not one.",
    ]


def problems(data, skill_root=None):
    """What makes the ledger untrustworthy, one line each."""
    out = []
    text = None
    if skill_root and os.path.isdir(skill_root):
        parts = []
        for base, _, files in os.walk(skill_root):
            for name in files:
                if name.endswith((".md", ".py", ".json", ".yaml", ".yml", ".txt")):
                    try:
                        with open(os.path.join(base, name), encoding="utf-8") as f:
                            parts.append(f.read())
                    except (OSError, UnicodeDecodeError):
                        pass
        text = "\n".join(parts)
    for it in data["items"]:
        tag = f"#{it['id']} {it['title'][:40]}"
        tier = it.get("tier")
        if tier and not it.get("why"):
            out.append(f"{tag}: tier {tier} with no reason (--why)")
        if tier in ("S", "A") and not it.get("result"):
            out.append(f"{tag}: tier {tier} without a try; S and A need --result "
                       "(what the skill's task came out as with it)")
        if tier in ("S", "A") and it.get("read") in ("excerpt", "unopened"):
            out.append(f"{tag}: tier {tier} judged on `{it['read']}` reading; open the source first")
        if it.get("kept") and tier not in ("S", "A"):
            out.append(f"{tag}: kept at tier {tier or 'none'}; only S and A are kept")
        if it.get("kept") and text is not None:
            needle = it.get("url") or it["title"]
            if needle not in text:
                out.append(f"{tag}: kept but cited nowhere in the skill; "
                           "saved where no run reads it")
        if KIND_TO_CHANNEL.get(it["kind"]) == "people" and not it.get("who"):
            out.append(f"{tag}: a person with no --who; name them and the work that shows "
                       "they do this (credits, portfolio, a job)")
    if "searches" in data:
        for ch, state in coverage(data):
            if state == "NOT SEARCHED":
                out.append(f"channel `{ch}` not searched; log the search, an empty one too")
        people = {it["who"].strip().lower() for it in data["items"]
                  if KIND_TO_CHANNEL.get(it["kind"]) == "people" and it.get("who")}
        if 0 < len(people) < MIN_PEOPLE:
            out.append(f"people: {len(people)} person(s); one or two people's habits are not "
                       f"the craft, find {MIN_PEOPLE} before a rule rests on them")
    out += pass_problems(data)
    return out


def coverage(data):
    rows = []
    for ch in CHANNELS:
        searches = [s for s in data["searches"] if s["channel"] == ch]
        found = sum(1 for it in data["items"] if KIND_TO_CHANNEL.get(it["kind"]) == ch)
        if not searches and not found:
            rows.append((ch, "NOT SEARCHED"))
        elif not found:
            qs = "; ".join(s["query"] for s in searches)[:60]
            rows.append((ch, f"searched, nothing added ({qs})"))
        else:
            logged = f"{len(searches)} search(es)" if searches else "no search logged"
            rows.append((ch, f"{logged}, {found} find(s)"))
    return rows


# --- before / after: what the edit changed, on the skill's own metrics -----------------

METRICS_HEAD = re.compile(r"^#{1,6}\s+.*(metrics|метрик)", re.I)
ANY_HEAD = re.compile(r"^#{1,6}\s")
TABLE_ROW = re.compile(r"^\s*\|\s*([^|]+?)\s*\|")
BOLD_ITEM = re.compile(r"^\s*[-*+]\s+\*\*([^*]+?)[:.]?\*\*")


def skill_metrics(skill_root):
    """{section heading: [metric names]} from every Metrics section of the skill.

    The convention `skill_standards.py` checks: a heading with «Metrics» or «Метрики»,
    then table rows (the name is the first cell) or list items (the name is in bold).
    """
    sections = {}
    for base, _, files in os.walk(skill_root):
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            path = os.path.join(base, name)
            try:
                with open(path, encoding="utf-8") as f:
                    lines = f.read().splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            current = None
            for line in lines:
                if METRICS_HEAD.match(line):
                    current = f"{os.path.relpath(path, skill_root)}: {line.lstrip('#').strip()}"
                    sections[current] = []
                    continue
                if ANY_HEAD.match(line):
                    current = None
                    continue
                if current is None:
                    continue
                m = TABLE_ROW.match(line) or BOLD_ITEM.match(line)
                if not m:
                    continue
                cell = m.group(1).strip().strip("*").strip()
                if not cell or set(cell) <= set("-: ") or cell.lower() in ("metric", "метрика"):
                    continue
                sections[current].append(cell)
    return {k: v for k, v in sections.items() if v}


def parse_metric(arg):
    """'Name=7: grounds' -> (name, 7, grounds); raises ValueError with what is missing."""
    m = re.match(r"^\s*(.+?)\s*=\s*(\d{1,2})\s*(?::\s*(.*))?$", arg, re.S)
    if not m:
        raise ValueError(f'`{arg}`: write it as "Name=7: the grounds"')
    name, score, why = m.group(1), int(m.group(2)), (m.group(3) or "").strip()
    if not 1 <= score <= 10:
        raise ValueError(f"`{name}`: a score is 1 to 10, got {score}")
    if not why:
        raise ValueError(f"`{name}={score}`: no grounds. Say what in the output earned it, "
                         "in a sentence a reader could check")
    return name, score, why


def tree_hash(skill_root):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(skill_root):
        dirs[:] = sorted(d for d in dirs if d not in ("__pycache__", ".git"))
        for name in sorted(files):
            path = os.path.join(base, name)
            h.update(os.path.relpath(path, skill_root).replace(os.sep, "/").encode())
            with open(path, "rb") as f:
                h.update(f.read())
    return h.hexdigest()[:16]


def sqs_score(skill_root, skill, skills_root):
    """`check --score` on a temporary copy named after the skill, for both sides alike.

    Before is usually a scratch copy and after the installed folder. Scored where they lie,
    the copy loses points the edit never caused: SP004 for a folder name unlike `name:`
    and ST003 for every relative link to a sibling skill (rolik, 12.12.2026: 83 on the
    copy, 99 in place, same files). Copying both sides the same way keeps whatever such
    findings remain equal on both, so they cancel in the change.
    """
    sqs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sqs.py")
    tmp = tempfile.mkdtemp(prefix="sqs-score-")
    try:
        target = os.path.join(tmp, skill)
        shutil.copytree(skill_root, target,
                        ignore=shutil.ignore_patterns("__pycache__", ".git"))
        run = subprocess.run([sys.executable, sqs, "check", target, "--score",
                              "--skills-dir", skills_root],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=300)
        m = re.search(r"score (\d+)/100", run.stdout)
        return int(m.group(1)) if m else None
    except (OSError, subprocess.SubprocessError, shutil.Error):
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def objective(skill_root, data, skill, skills_root):
    """Numbers the edit changed that need no judge. None means not measured, never 0."""
    md_lines, skill_lines = 0, None
    for base, dirs, files in os.walk(skill_root):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for name in files:
            if name.endswith(".md"):
                with open(os.path.join(base, name), encoding="utf-8", errors="replace") as f:
                    n = sum(1 for _ in f)
                md_lines += n
                if name == "SKILL.md" and base == skill_root:
                    skill_lines = n
    cited = None
    if data.get("items"):
        bad = problems({"items": [it for it in data["items"] if it.get("kept")]}, skill_root)
        kept = sum(1 for it in data["items"] if it.get("kept"))
        cited = kept - sum(1 for p in bad if "cited nowhere" in p)
    return {"sqs check score (/100)": sqs_score(skill_root, skill, skills_root),
            "SKILL.md lines": skill_lines,
            "all .md lines": md_lines, "kept finds cited in the skill": cited}


def snapshot(stage, skill_root, data, metric_args, task, skill, skills_root, live_root=None):
    """One side of a before/after pair. Returns (record, error).

    Names are checked against the scored version and the live one together: an edit that
    adds a metric still needs the old version scored on it, or the change on the new
    metric is never measured.
    """
    try:
        scores = [parse_metric(m) for m in metric_args]
    except ValueError as e:
        return None, str(e)
    if not scores:
        return None, "give the skill's metrics: --metric \"Name=4: grounds\" once per metric"
    names = [n for n, _, _ in scores]
    sections = skill_metrics(skill_root)
    if live_root and os.path.abspath(live_root) != os.path.abspath(skill_root):
        for k, v in skill_metrics(live_root).items():
            have = sections.setdefault(k, [])
            have += [n for n in v if n not in have]
    known = {n.lower(): n for ns in sections.values() for n in ns}
    if sections:
        unknown = [n for n in names if n.lower() not in known]
        if unknown:
            return None, ("not a metric of this skill: " + ", ".join(unknown)
                          + "\n  its metrics: " + "; ".join(
                              f"{s} -> {', '.join(ns)}" for s, ns in sections.items()))
        if len(sections) == 1:
            (only,) = sections.values()
            missing = [n for n in only if n.lower() not in {x.lower() for x in names}]
            if missing:
                return None, "score every metric of the skill, missing: " + ", ".join(missing)
    rec = {"stage": stage, "date": today(), "hash": tree_hash(skill_root),
           "metrics": {known.get(n.lower(), n): {"score": s, "why": w} for n, s, w in scores},
           "objective": objective(skill_root, data, skill, skills_root)}
    if task:
        rec["task"] = task
    return rec, None


def open_pass(data):
    passes = data.get("passes") or []
    if passes and "after" not in passes[-1]:
        return passes[-1]
    return None


def pass_problems(data):
    out = []
    for i, p in enumerate(data.get("passes") or [], 1):
        if "after" not in p:
            continue
        b, a = p["before"], p["after"]
        if b["hash"] == a["hash"]:
            out.append(f"change pass {i}: the skill's files are identical before and after; "
                       "nothing was changed, so nothing was measured")
        if set(b["metrics"]) != set(a["metrics"]):
            out.append(f"change pass {i}: before and after scored different metrics; "
                       "a change is read only on the same ones")
    return out


def delta_rows(p):
    b, a = p["before"], p.get("after")
    rows = []
    for name, bv in b["metrics"].items():
        av = (a or {}).get("metrics", {}).get(name)
        d = None if av is None else av["score"] - bv["score"]
        rows.append({"metric": name, "before": bv["score"], "after": av and av["score"],
                     "delta": d, "noise": d is not None and abs(d) < NOISE,
                     "why_before": bv["why"], "why_after": av and av["why"]})
    obj = []
    for name, bv in b["objective"].items():
        av = (a or {}).get("objective", {}).get(name)
        d = None if bv is None or av is None else av - bv
        obj.append({"measure": name, "before": bv, "after": av, "delta": d})
    return rows, obj


def fmt_delta(d):
    return "-" if d is None else (f"+{d}" if d > 0 else str(d))


def render_delta(data):
    passes = data.get("passes") or []
    if not passes:
        return ("no change pass yet: `scout before <skill> --task ... --metric ...` "
                "before the edit, `scout after` once it is made")
    p = passes[-1]
    rows, obj = delta_rows(p)
    a = p.get("after")
    head = (f"change: {data['skill']}   before {p['before']['date']} ({p['before']['hash']})"
            f"   after {a['date'] + ' (' + a['hash'] + ')' if a else 'NOT SCORED YET'}")
    lines = [head]
    if p["before"].get("task"):
        lines.append(f"scored on: {p['before']['task']}")
    lines += ["", "| metric | before | after | change | grounds for the after score |",
              "|---|---|---|---|---|"]
    for r in rows:
        mark = " (noise?)" if r["noise"] and r["delta"] else ""
        lines.append(f"| {r['metric']} | {r['before']} | {r['after'] or '-'} | "
                     f"{fmt_delta(r['delta'])}{mark} | {r['why_after'] or ''} |")
    scored = [r for r in rows if r["delta"] is not None]
    if scored:
        bsum = sum(r["before"] for r in scored)
        asum = sum(r["after"] for r in scored)
        lines.append(f"| **mean** | {bsum / len(scored):.1f} | {asum / len(scored):.1f} | "
                     f"{fmt_delta(round((asum - bsum) / len(scored), 1))} | |")
    lines += ["", "| measured without a judge | before | after | change |", "|---|---|---|---|"]
    for o in obj:
        show = lambda v: "not measured" if v is None else v  # noqa: E731
        lines.append(f"| {o['measure']} | {show(o['before'])} | {show(o['after'])} | "
                     f"{fmt_delta(o['delta'])} |")
    if any(r["noise"] and r["delta"] for r in rows):
        lines += ["", f"(noise?) = a change under {NOISE} points from one judge: one picture "
                  "scored 8 and 5 from two judges (dizayn, 12.12.2026, seen once). Score it "
                  "again blind, or report it as no clear change."]
    bad = pass_problems({"passes": [p]})
    if bad:
        lines += ["", "problems"] + [f"  {x}" for x in bad]
    return "\n".join(lines)


def render(data, skill_root=None):
    items = data["items"]
    tried = sum(1 for it in items if it.get("result"))
    kept = sum(1 for it in items if it.get("kept"))
    last = max([s["date"] for s in data["searches"]] + [it["date"] for it in items], default=None)
    lines = [f"scout: {data['skill']}   last activity {last or 'never'}   "
             f"{len(items)} found, {tried} tried, {kept} kept", "", "channels"]
    for ch, state in coverage(data):
        lines.append(f"  {ch:<9} {state}")
    order = {t: i for i, t in enumerate(TIERS)}
    ranked = sorted(items, key=lambda it: (order.get(it.get("tier"), 9), it["id"]))
    lines += ["", "| tier | id | kind | read | tried | kept | find | why |",
              "|---|---|---|---|---|---|---|---|"]
    for it in ranked:
        title = it["title"] + (f" ({it['url']})" if it.get("url") else "")
        if it.get("who"):
            title += f" [who: {it['who']}]"
        lines.append(f"| {it.get('tier') or '-'} | {it['id']} | {it['kind']} | "
                     f"{it.get('read', 'unopened')} | {'yes' if it.get('result') else 'no'} | "
                     f"{'yes' if it.get('kept') else ''} | {title} | {it.get('why', '')} |")
    bad = problems(data, skill_root)
    lines += ["", "problems" if bad else "problems: none"]
    lines += [f"  {p}" for p in bad]
    untiered = sum(1 for it in items if not it.get("tier"))
    if untiered:
        lines.append(f"  {untiered} find(s) not tiered yet")
    if data.get("passes"):
        lines += ["", render_delta(data)]
    return "\n".join(lines), bad


def due(skills_root, ldir, days):
    rows = []
    now = dt.date.fromisoformat(today())
    for name in sorted(os.listdir(skills_root)):
        if name.startswith(".") or not os.path.isfile(os.path.join(skills_root, name, "SKILL.md")):
            continue
        path = os.path.join(ldir, name + ".json")
        if not os.path.isfile(path):
            rows.append((name, None))
            continue
        data = load(path, name)
        dates = [s["date"] for s in data["searches"]] + [it["date"] for it in data["items"]]
        if not dates:
            rows.append((name, None))
            continue
        age = (now - dt.date.fromisoformat(max(dates))).days
        if age >= days:
            rows.append((name, age))
    return rows


def main(argv, skills_root):
    ap = argparse.ArgumentParser(prog="sqs.py scout",
                                 description="how others do what a skill does: a ledger")
    ap.add_argument("action", choices=("plan", "log", "add", "tier", "keep", "show", "due",
                                       "before", "after", "delta"))
    ap.add_argument("rest", nargs="*", help="the skill, then an id and a tier for `tier`")
    ap.add_argument("--ledger-dir")
    ap.add_argument("--topic", help="plan: what to search for (default: the skill's name)")
    ap.add_argument("--channel", choices=tuple(CHANNELS), help="log: which channel")
    ap.add_argument("--query", help="log: the exact search")
    ap.add_argument("--found", type=int, default=0, help="log: how many results looked relevant")
    ap.add_argument("--kind", choices=tuple(KIND_TO_CHANNEL), help="add: what the find is")
    ap.add_argument("--url")
    ap.add_argument("--title")
    ap.add_argument("--read", choices=READ, help="how far the source was read")
    ap.add_argument("--who", help="add, people channel: who the person is and the work that "
                                  "shows they do this (credits, portfolio, a job)")
    ap.add_argument("--task", help="before: the one task both versions are scored on")
    ap.add_argument("--metric", action="append", default=[],
                    help='before/after: "Name=7: grounds", once per metric of the skill')
    ap.add_argument("--skill-dir", help="before/after: score a copy of the skill instead "
                                        "(the version before the edit, restored from git)")
    ap.add_argument("--why", help="tier: the grounds, in one sentence")
    ap.add_argument("--result", help="tier: what the try produced (a path or one line)")
    ap.add_argument("--days", type=int, default=60, help="due: older than this counts")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--enforce", action="store_true",
                    help="show: exit 1 on problems (off by default: a new gate observes first)")
    a = ap.parse_args(argv)
    ldir = ledger_dir(skills_root, a.ledger_dir)

    if a.action == "due":
        rows = due(skills_root, ldir, a.days)
        if a.format == "json":
            print(json.dumps([{"skill": n, "days": d} for n, d in rows], indent=2))
        else:
            for name, age in rows:
                print(f"{name:<28} {'never scouted' if age is None else f'{age} days since last scout'}")
            print(f"\n{len(rows)} skill(s) due (threshold {a.days} days)")
        return 0

    if not a.rest:
        print("scout: name the skill", file=sys.stderr)
        return 2
    skill = a.rest[0]
    skill_root = os.path.join(skills_root, skill)
    if not os.path.isfile(os.path.join(skill_root, "SKILL.md")):
        print(f"scout: no skill `{skill}` in {skills_root}", file=sys.stderr)
        return 2
    path = os.path.join(ldir, skill + ".json")
    data = load(path, skill)

    if a.action == "plan":
        print("\n".join(plan_lines(skill, a.topic or skill, skills_root)))
        return 0

    if a.action == "log":
        if not (a.channel and a.query):
            print("scout log: --channel and --query are required", file=sys.stderr)
            return 2
        data["searches"].append({"channel": a.channel, "query": a.query,
                                 "found": a.found, "date": today()})
        save(path, data)
        print(f"logged: {a.channel} \"{a.query}\" ({a.found} relevant)")
        return 0

    if a.action == "add":
        if not (a.kind and a.title):
            print("scout add: --kind and --title are required", file=sys.stderr)
            return 2
        if a.url and any(it.get("url") == a.url for it in data["items"]):
            old = next(it for it in data["items"] if it.get("url") == a.url)
            print(f"already in the ledger as #{old['id']}: {old['title']}")
            return 0
        if KIND_TO_CHANNEL[a.kind] == "people" and not a.who:
            print("scout add: a person needs --who: who they are and the work that shows "
                  "they do this (credits, portfolio, a job). Someone who only talks about "
                  "the craft is an article, not a practitioner", file=sys.stderr)
            return 2
        ident = max([it["id"] for it in data["items"]], default=0) + 1
        rec = {"id": ident, "kind": a.kind, "title": a.title, "url": a.url,
               "read": a.read or "unopened", "date": today()}
        if a.who:
            rec["who"] = a.who
        data["items"].append(rec)
        save(path, data)
        print(f"#{ident} added ({a.kind}, {a.read or 'unopened'})")
        return 0

    if a.action in ("before", "after"):
        root = os.path.abspath(os.path.expanduser(a.skill_dir)) if a.skill_dir else skill_root
        if not os.path.isfile(os.path.join(root, "SKILL.md")):
            print(f"scout {a.action}: no SKILL.md in {root}", file=sys.stderr)
            return 2
        current = open_pass(data)
        if a.action == "before" and current:
            print(f"scout before: a pass opened {current['before']['date']} has no `after` "
                  "yet; score it, or it stays the open one", file=sys.stderr)
            return 2
        if a.action == "after" and not current:
            print("scout after: no `before` to compare with. Restore the old version from git "
                  "into a scratch folder and score it with `before --skill-dir`, the same "
                  "task, then `after`", file=sys.stderr)
            return 2
        if a.action == "before" and not a.task:
            print("scout before: --task names the one task both versions are scored on "
                  "(the try's task, a real past run)", file=sys.stderr)
            return 2
        rec, err = snapshot(a.action, root, data, a.metric, a.task, skill, skills_root,
                            live_root=skill_root)
        if err:
            print(f"scout {a.action}: {err}", file=sys.stderr)
            return 2
        if a.action == "after":
            missing = set(current["before"]["metrics"]) - set(rec["metrics"])
            if missing:
                print("scout after: score the same metrics as before, missing: "
                      + ", ".join(sorted(missing)), file=sys.stderr)
                return 2
            if rec["hash"] == current["before"]["hash"]:
                print("scout after: the skill's files are the same as at `before`; make the "
                      "edit first, or point --skill-dir at the edited copy", file=sys.stderr)
                return 2
            current["after"] = rec
        else:
            data.setdefault("passes", []).append({"before": rec})
        save(path, data)
        print(f"{a.action} scored: " + ", ".join(
            f"{n} {v['score']}" for n, v in rec["metrics"].items()))
        if a.action == "after":
            print("\n" + render_delta(data))
        return 0

    if a.action == "delta":
        if a.format == "json":
            passes = data.get("passes") or []
            rows, obj = delta_rows(passes[-1]) if passes else ([], [])
            print(json.dumps({"skill": skill, "pass": passes[-1] if passes else None,
                              "metrics": rows, "measured": obj,
                              "problems": pass_problems(data)}, ensure_ascii=False, indent=2))
        else:
            print(render_delta(data))
        return 0

    if a.action in ("tier", "keep"):
        if len(a.rest) < 2 or not a.rest[1].isdigit():
            print(f"scout {a.action}: give the find's id", file=sys.stderr)
            return 2
        it = item(data, int(a.rest[1]))
        if it is None:
            print(f"scout: no find #{a.rest[1]}", file=sys.stderr)
            return 2
        if a.action == "tier":
            if len(a.rest) < 3 or a.rest[2].upper() not in TIERS:
                print("scout tier: give a tier, one of " + " ".join(TIERS), file=sys.stderr)
                return 2
            it["tier"] = a.rest[2].upper()
            for key in ("why", "result", "read"):
                if getattr(a, key):
                    it[key] = getattr(a, key)
            it["date"] = today()
            note = [p for p in problems({"items": [it]}) if f"#{it['id']} " in p]
            save(path, data)
            print(f"#{it['id']} -> {it['tier']} ({TIER_MEANING[it['tier']]})")
            for p in note:
                print("  " + p)
            return 0
        it["kept"] = True
        it["date"] = today()
        save(path, data)
        print(f"#{it['id']} kept; cite it in the skill (Reference works, or the rule it changed)")
        return 0

    text, bad = render(data, skill_root)
    if a.format == "json":
        print(json.dumps({"ledger": data, "coverage": dict(coverage(data)),
                          "problems": bad}, ensure_ascii=False, indent=2))
    else:
        print(text)
    return 1 if (bad and a.enforce) else 0
