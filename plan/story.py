"""Ask the backlog one question without reading all of it (backlog.json is ~650 kB).

    python3 plan/story.py ready            what can start now, most useful first
    python3 plan/story.py show E02-S05     one story, as a brief for the lead and the worker
    python3 plan/story.py done E02-S05 --pr 21 [--model sonnet] [--tokens 56000]

Standard library only (Python 3.12+).
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parent
BACKLOG = PLAN / "backlog.json"
PRIORITY = {"must": 0, "should": 1, "could": 2}


def ticket(story_id: str) -> str:
    """E02-S05 -> DBF-205 (epic x 100 + story)."""
    return f"DBF-{int(story_id[1:3]) * 100 + int(story_id[5:7])}"


def unlocks(story_id: str, stories: dict[str, dict]) -> int:
    """How many unfinished stories wait for this one, directly or not."""
    found: set[str] = set()
    todo = [story_id]
    while todo:
        current = todo.pop()
        for sid, story in stories.items():
            if sid not in found and current in story["depends_on"]:
                found.add(sid)
                todo.append(sid)
    return sum(stories[sid]["status"] != "done" for sid in found)


def is_ready(story: dict, stories: dict[str, dict]) -> bool:
    done = all(stories[d]["status"] == "done" for d in story["depends_on"])
    return story["status"] != "done" and done


def print_ready(backlog: dict, stories: dict[str, dict]) -> None:
    for phase in backlog["meta"]["phases"]:
        epics = [e for e in backlog["epics"] if e["phase"] == phase["id"]]
        inside = [s for e in epics for s in e["stories"]]
        done = sum(s["status"] == "done" for s in inside)
        print(f"{phase['id']} {phase['title']}: {done}/{len(inside)} done")
    ready = [s for s in stories.values() if is_ready(s, stories)]
    ready.sort(key=lambda s: (PRIORITY[s["priority"]], -unlocks(s["id"], stories), s["id"]))
    for title, wanted in (("To decide with Leo", True), ("To build", False)):
        print(f"\n{title}")
        for s in ready:
            if (s["type"] == "decision") == wanted:
                how = "" if wanted else f" · {s['estimate']['model']}/{s['estimate']['effort']}"
                print(
                    f"  {s['id']} {s['title']} · {s['priority']} · {s['size']}{how}"
                    f" · unlocks {unlocks(s['id'], stories)}"
                )


def print_story(story: dict, stories: dict[str, dict]) -> None:
    e = story["estimate"]
    print(f"{story['id']} ({ticket(story['id'])}) {story['title']}")
    print(f"{story['type']} · {story['priority']} · size {story['size']} · {story['status']}")
    print(f"Worker: {e['model']}, {e['effort']} effort, ~{e['tokens'] // 1000}k tokens ({e['why']})")
    print(f"\nGoal: {story['user_story']}\n\nAcceptance criteria (binding):")
    for criterion in story["acceptance_criteria"]:
        print(f"- {criterion}")
    print(f"\nCheck: {story['check']}")
    if story["decision"]:
        d = story["decision"]
        print(f"\nDecision: {d['question']}")
        for o in d["options"]:
            print(f"- {o['label']}\n  + {o['pros']}\n  - {o['cons']}")
        print(f"Recommendation: {d['recommendation']}")
    if story["resolves"]:
        print(f"Resolves: {', '.join(story['resolves'])} (kb/03)")
    print(f"\nNotes (hints, a simpler way is welcome): {story['description']}")
    for t in story["subtasks"]:
        print(f"- {t['title']}: {t['detail']}")
    print("\nDepends on:")
    for d in story["depends_on"] or ["nothing"]:
        print(f"- {d}" + (f" {stories[d]['title']} ({stories[d]['status']})" if d in stories else ""))


def refusal(story: dict, args: argparse.Namespace, backlog: dict, stories: dict) -> str | None:
    """Why this story can't be marked done with these values, if there is a reason."""
    waiting = [d for d in story["depends_on"] if stories[d]["status"] != "done"]
    if waiting:
        return f"{story['id']} still depends on {', '.join(waiting)}"
    models = [m["key"] for m in backlog["meta"]["models"]]
    if args.model and args.model not in models:
        return f"unknown model '{args.model}' (known: {', '.join(models)})"
    if args.pr < 1 or (args.tokens is not None and args.tokens < 1):
        return "--pr and --tokens must be positive"
    return None


def mark_done(story: dict, args: argparse.Namespace, backlog: dict) -> None:
    story["status"] = "done"
    result = story.setdefault("result", {"prs": []})
    if args.pr not in result["prs"]:
        result["prs"].append(args.pr)
    if args.model:
        result["model"] = args.model
    if args.tokens:
        result["tokens"] = args.tokens
    BACKLOG.write_text(json.dumps(backlog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, str(PLAN / "build.py")], check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Ask the backlog one question.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ready", help="what can start now")
    show = commands.add_parser("show", help="print one story")
    done = commands.add_parser("done", help="mark a merged story done")
    for command in (show, done):
        command.add_argument("id", metavar="STORY")
    done.add_argument("--pr", type=int, required=True)
    done.add_argument("--model")
    done.add_argument("--tokens", type=int, help="tokens the worker really used")
    args = parser.parse_args()

    backlog = json.loads(BACKLOG.read_text(encoding="utf-8"))
    stories = {s["id"]: s for e in backlog["epics"] for s in e["stories"]}
    if args.command == "ready":
        print_ready(backlog, stories)
        return 0
    if args.id not in stories:
        print(f"unknown story '{args.id}'", file=sys.stderr)
        return 2
    if args.command == "show":
        print_story(stories[args.id], stories)
    else:
        reason = refusal(stories[args.id], args, backlog, stories)
        if reason:
            print(reason, file=sys.stderr)
            return 2
        mark_done(stories[args.id], args, backlog)
    return 0


if __name__ == "__main__":
    sys.exit(main())
