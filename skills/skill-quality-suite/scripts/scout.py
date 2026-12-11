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
- `due` lists the skills nobody has compared with outside work for N days.

    sqs.py scout plan <skill> --topic "..."     the channels, with searches ready to run
    sqs.py scout log  <skill> --channel video --query "..." --found 3
    sqs.py scout add  <skill> --kind repo --url URL --title "..." [--read full]
    sqs.py scout tier <skill> ID S --why "..." [--result PATH_OR_NOTE] [--read full]
    sqs.py scout keep <skill> ID
    sqs.py scout show <skill> [--format json] [--enforce]
    sqs.py scout due [--days 60]

Offline and standard library only: the searching is done by the agent with its own
tools; this records what was searched, found, tried and kept. The ledger lives in
`<skills dir>/.sqs/scout/<skill>.json` (or `--ledger-dir`, or $SQS_SCOUT_DIR).
"""
import argparse
import datetime as dt
import json
import os
import sys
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
}
KIND_TO_CHANNEL = {k: ch for ch, kinds in CHANNELS.items() for k in kinds}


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
        lines.append(f"| {it.get('tier') or '-'} | {it['id']} | {it['kind']} | "
                     f"{it.get('read', 'unopened')} | {'yes' if it.get('result') else 'no'} | "
                     f"{'yes' if it.get('kept') else ''} | {title} | {it.get('why', '')} |")
    bad = problems(data, skill_root)
    lines += ["", "problems" if bad else "problems: none"]
    lines += [f"  {p}" for p in bad]
    untiered = sum(1 for it in items if not it.get("tier"))
    if untiered:
        lines.append(f"  {untiered} find(s) not tiered yet")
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
    ap.add_argument("action", choices=("plan", "log", "add", "tier", "keep", "show", "due"))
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
        ident = max([it["id"] for it in data["items"]], default=0) + 1
        data["items"].append({"id": ident, "kind": a.kind, "title": a.title, "url": a.url,
                              "read": a.read or "unopened", "date": today()})
        save(path, data)
        print(f"#{ident} added ({a.kind}, {a.read or 'unopened'})")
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
