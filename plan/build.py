"""Validate plan/backlog.json and render plan/backlog.js and plan/ROADMAP.md.

Usage:
    python3 plan/build.py          validate, then write backlog.js and ROADMAP.md
    python3 plan/build.py --check  validate only

Standard library only (Python 3.12+).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PLAN_DIR = Path(__file__).resolve().parent
BACKLOG_JSON = PLAN_DIR / "backlog.json"
BACKLOG_JS = PLAN_DIR / "backlog.js"
ROADMAP_MD = PLAN_DIR / "ROADMAP.md"

STORY_TYPES = {"decision", "feature", "test", "research", "chore", "docs"}
PRIORITIES = {"must", "should", "could"}
SIZES = {"S", "M", "L", "XL"}
STATUSES = {"todo", "doing", "done"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
QUESTION_ID = re.compile(r"^Q\d+$")
OPEN_QUESTIONS_MD = PLAN_DIR.parent / "kb" / "03-open-questions.md"


def open_questions() -> list[str]:
    """Question ids still open in kb/03 (lines like '7. **Title**'). Answered ones are deleted there."""
    if not OPEN_QUESTIONS_MD.exists():
        return []
    text = OPEN_QUESTIONS_MD.read_text(encoding="utf-8")
    return [f"Q{n}" for n in re.findall(r"^(\d+)\. \*\*", text, flags=re.MULTILINE)]


OPEN_QUESTIONS = open_questions()

EPIC_ID = re.compile(r"^E\d{2}$")
STORY_ID = re.compile(r"^E\d{2}-S\d{2}$")
SUBTASK_ID = re.compile(r"^E\d{2}-S\d{2}-T\d{2}$")

EPIC_FIELDS = ["id", "phase", "title", "goal", "showcase_value", "kb_refs", "stories"]
STORY_FIELDS = [
    "id",
    "title",
    "type",
    "user_story",
    "description",
    "acceptance_criteria",
    "subtasks",
    "decision",
    "resolves",
    "depends_on",
    "priority",
    "size",
    "estimate",
    "tags",
    "check",
    "status",
]
SUBTASK_FIELDS = ["id", "title", "detail"]
ESTIMATE_FIELDS = ["tokens", "model", "effort", "why"]
DECISION_FIELDS = ["question", "options", "recommendation", "blocks"]
OPTION_FIELDS = ["label", "pros", "cons"]


# --------------------------------------------------------------------------- validation


def missing(obj: dict, fields: list[str], where: str, errors: list[str]) -> bool:
    """Record every field of `fields` absent from `obj`. Return True if any is missing."""
    absent = [f for f in fields if f not in obj]
    for field in absent:
        errors.append(f"{where}: missing field '{field}'")
    return bool(absent)


def validate_meta(meta: dict, errors: list[str]) -> tuple[set[str], set[str]]:
    """Check meta and return the allowed phase ids and model keys."""
    missing(meta, ["project", "models", "phases"], "meta", errors)
    phases = {p.get("id") for p in meta.get("phases", [])}
    models = {m.get("key") for m in meta.get("models", [])}
    for model in meta.get("models", []):
        missing(
            model, ["key", "id", "label"], f"meta.models[{model.get('key')}]", errors
        )
    for phase in meta.get("phases", []):
        missing(phase, ["id", "title"], f"meta.phases[{phase.get('id')}]", errors)
    return phases, models


def validate_decision(story: dict, where: str, errors: list[str]) -> None:
    decision = story.get("decision")
    if story.get("type") != "decision":
        if decision is not None:
            errors.append(f"{where}: 'decision' must be null unless type is 'decision'")
        return
    if not isinstance(decision, dict):
        errors.append(f"{where}: decision story needs a 'decision' object")
        return
    missing(decision, DECISION_FIELDS, f"{where}.decision", errors)
    options = decision.get("options", [])
    if len(options) < 2:
        errors.append(
            f"{where}: decision needs at least 2 options (has {len(options)})"
        )
    for i, option in enumerate(options, 1):
        missing(option, OPTION_FIELDS, f"{where}.decision.options[{i}]", errors)
    if not str(decision.get("recommendation", "")).strip():
        errors.append(f"{where}: decision needs a non-empty 'recommendation'")


def validate_story(
    story: dict, epic_id: str, models: set[str], errors: list[str]
) -> None:
    sid = story.get("id", "?")
    where = f"story {sid}"
    missing(story, STORY_FIELDS, where, errors)

    if not STORY_ID.match(sid):
        errors.append(f"{where}: id must look like E##-S##")
    elif not sid.startswith(epic_id + "-"):
        errors.append(f"{where}: id must start with its epic id '{epic_id}-'")

    for field, allowed in (
        ("type", STORY_TYPES),
        ("priority", PRIORITIES),
        ("size", SIZES),
        ("status", STATUSES),
    ):
        value = story.get(field)
        if field in story and value not in allowed:
            errors.append(f"{where}: {field} '{value}' not in {sorted(allowed)}")

    estimate = story.get("estimate")
    if isinstance(estimate, dict):
        missing(estimate, ESTIMATE_FIELDS, f"{where}.estimate", errors)
        if "model" in estimate and estimate["model"] not in models:
            errors.append(
                f"{where}: estimate.model '{estimate['model']}' not in {sorted(models)}"
            )
        if "effort" in estimate and estimate["effort"] not in EFFORTS:
            errors.append(f"{where}: estimate.effort '{estimate['effort']}' not in {sorted(EFFORTS)}")
        tokens = estimate.get("tokens")
        if "tokens" in estimate and (not isinstance(tokens, int) or tokens <= 0):
            errors.append(f"{where}: estimate.tokens must be a positive integer")
    elif "estimate" in story:
        errors.append(f"{where}: estimate must be an object")

    for i, subtask in enumerate(story.get("subtasks", []), 1):
        tid = subtask.get("id", "?")
        missing(subtask, SUBTASK_FIELDS, f"{where}.subtasks[{i}]", errors)
        if not SUBTASK_ID.match(tid):
            errors.append(f"subtask {tid}: id must look like E##-S##-T##")
        elif not tid.startswith(sid + "-"):
            errors.append(f"subtask {tid}: id must start with its story id '{sid}-'")

    for q in story.get("resolves", []):
        if not QUESTION_ID.match(q):
            errors.append(f"{where}: resolves '{q}' must look like Q<number>")

    validate_decision(story, where, errors)


def find_cycle(graph: dict[str, list[str]]) -> list[str] | None:
    """Return one dependency cycle as a list of ids, or None. Iterative DFS."""
    WHITE, GREY, BLACK = 0, 1, 2
    colour = dict.fromkeys(graph, WHITE)
    for start, neighbours in graph.items():
        if colour[start] != WHITE:
            continue
        stack = [(start, iter(neighbours))]
        path = [start]
        colour[start] = GREY
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                colour[node] = BLACK
                stack.pop()
                path.pop()
            elif colour.get(child) == GREY:
                return path[path.index(child) :] + [child]
            elif colour.get(child) == WHITE:
                colour[child] = GREY
                stack.append((child, iter(graph[child])))
                path.append(child)
    return None


def validate(backlog: dict) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for the whole backlog."""
    errors: list[str] = []
    warnings: list[str] = []
    if missing(backlog, ["meta", "epics"], "backlog", errors):
        return errors, warnings

    phases, models = validate_meta(backlog["meta"], errors)
    seen: set[str] = set()
    stories: dict[str, dict] = {}

    for epic in backlog["epics"]:
        eid = epic.get("id", "?")
        missing(epic, EPIC_FIELDS, f"epic {eid}", errors)
        if not EPIC_ID.match(eid):
            errors.append(f"epic {eid}: id must look like E##")
        if epic.get("phase") not in phases:
            errors.append(
                f"epic {eid}: phase '{epic.get('phase')}' not in {sorted(phases)}"
            )
        for story in epic.get("stories", []):
            validate_story(story, eid, models, errors)
            stories[story.get("id", "?")] = story
        ids = [eid] + [
            x.get("id", "?")
            for s in epic.get("stories", [])
            for x in [s, *s.get("subtasks", [])]
        ]
        for item_id in ids:
            if item_id in seen:
                errors.append(f"duplicate id '{item_id}'")
            seen.add(item_id)

    for sid, story in stories.items():
        for dep in story.get("depends_on", []):
            if dep not in stories:
                errors.append(f"story {sid}: depends_on '{dep}' is not a known story")
        blocks = (story.get("decision") or {}).get("blocks", [])
        for blocked in blocks:
            if blocked not in stories:
                errors.append(
                    f"story {sid}: decision.blocks '{blocked}' is not a known story"
                )

    graph = {
        sid: [d for d in s.get("depends_on", []) if d in stories]
        for sid, s in stories.items()
    }
    cycle = find_cycle(graph)
    if cycle:
        errors.append("dependency cycle: " + " -> ".join(cycle))

    resolved = {q for s in stories.values() for q in s.get("resolves", [])}
    unresolved = [q for q in OPEN_QUESTIONS if q not in resolved]
    if unresolved:
        warnings.append(
            "open questions not resolved by any story: " + ", ".join(unresolved)
        )
    return errors, warnings


# --------------------------------------------------------------------------- rendering


def fmt_tokens(n: int) -> str:
    if n == 0:
        return "0"
    return f"{n / 1000:,.0f}k" if n < 1_000_000 else f"{n / 1_000_000:,.2f}M"


def story_tokens(story: dict) -> int:
    return story["estimate"]["tokens"]


def cell(text: str) -> str:
    """Make text safe inside a Markdown table cell."""
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_story(story: dict, models: dict[str, str]) -> list[str]:
    est = story["estimate"]
    deps = ", ".join(f"[{d}](#{d.lower()})" for d in story["depends_on"]) or "none"
    lines = [
        f'<a id="{story["id"].lower()}"></a>',
        f"#### {story['id']} · {story['title']}",
        "",
        (
            f"`{story['type']}` · priority **{story['priority']}** · size **{story['size']}** · "
            f"~{fmt_tokens(est['tokens'])} tokens on **{models.get(est['model'], est['model'])}** "
            f"({est['why']})"
        ),
        "",
        f"> {story['user_story']}",
        "",
        story["description"],
        "",
    ]
    decision = story.get("decision")
    if decision:
        lines += [
            f"**Decision:** {decision['question']}",
            "",
            "| Option | Pros | Cons |",
            "|---|---|---|",
        ]
        lines += [
            f"| {cell(o['label'])} | {cell(o['pros'])} | {cell(o['cons'])} |"
            for o in decision["options"]
        ]
        lines += [
            "",
            f"*Recommendation, not decided:* {decision['recommendation']}",
            "",
        ]
    lines += ["**Acceptance criteria**", ""]
    lines += [f"- {c}" for c in story["acceptance_criteria"]]
    lines += ["", "**Subtasks**", ""]
    lines += [
        f"- [ ] `{t['id']}` {t['title']}: {t['detail']}" for t in story["subtasks"]
    ]
    lines += ["", f"**Depends on:** {deps}  ", f"**Check:** {story['check']}  "]
    extras = []
    if story["resolves"]:
        extras.append("**Resolves:** " + ", ".join(story["resolves"]))
    if story["tags"]:
        extras.append("**Tags:** " + ", ".join(f"`{t}`" for t in story["tags"]))
    if extras:
        lines.append(" · ".join(extras))
    return lines + [""]


def render_roadmap(backlog: dict) -> str:
    meta = backlog["meta"]
    models = {m["key"]: m["label"] for m in meta["models"]}
    by_phase = {
        p["id"]: [e for e in backlog["epics"] if e["phase"] == p["id"]]
        for p in meta["phases"]
    }

    out = [
        f"# {meta['project']} roadmap",
        "",
        "Generated by `python3 plan/build.py` from `plan/backlog.json`. Do not edit by hand.",
        "",
        "| Phase | Epics | Stories | Subtasks | Decisions | Tokens |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    totals = [0, 0, 0, 0, 0]
    for phase in meta["phases"]:
        stories = [s for e in by_phase[phase["id"]] for s in e["stories"]]
        row = [
            len(by_phase[phase["id"]]),
            len(stories),
            sum(len(s["subtasks"]) for s in stories),
            sum(s["type"] == "decision" for s in stories),
            sum(story_tokens(s) for s in stories),
        ]
        totals = [a + b for a, b in zip(totals, row)]
        out.append(
            f"| {phase['id']} {phase['title']} | {row[0]} | {row[1]} | {row[2]} | {row[3]} | {fmt_tokens(row[4])} |"
        )
    out.append(
        f"| **Total** | **{totals[0]}** | **{totals[1]}** | **{totals[2]}** | **{totals[3]}** | **{fmt_tokens(totals[4])}** |"
    )
    out.append("")

    for phase in meta["phases"]:
        epics = by_phase[phase["id"]]
        if not epics:
            continue
        out += [f"## {phase['id']} · {phase['title']}", ""]
        if phase.get("description"):
            out += [phase["description"], ""]
        for epic in epics:
            tokens = sum(story_tokens(s) for s in epic["stories"])
            out += [
                f"### {epic['id']} · {epic['title']}",
                "",
                f"**Goal:** {epic['goal']}  ",
                f"**Why it matters:** {epic['showcase_value']}  ",
                f"**Stories:** {len(epic['stories'])} · **Tokens:** {fmt_tokens(tokens)}"
                + (
                    f" · **Refs:** {', '.join(epic['kb_refs'])}"
                    if epic["kb_refs"]
                    else ""
                ),
                "",
                "| Story | Type | Priority | Size | Model | Tokens |",
                "|---|---|---|---|---|---:|",
            ]
            for s in epic["stories"]:
                out.append(
                    f"| [{s['id']}](#{s['id'].lower()}) {cell(s['title'])} | {s['type']} | {s['priority']} "
                    f"| {s['size']} | {models.get(s['estimate']['model'])} | {fmt_tokens(story_tokens(s))} |"
                )
            out.append("")
            for story in epic["stories"]:
                out += render_story(story, models)
    return "\n".join(out).rstrip() + "\n"


def summary(backlog: dict) -> str:
    stories = [s for e in backlog["epics"] for s in e["stories"]]
    subtasks = sum(len(s["subtasks"]) for s in stories)
    tokens = sum(story_tokens(s) for s in stories)
    return f"{len(backlog['epics'])} epics, {len(stories)} stories, {subtasks} subtasks, {tokens:,} tokens"


# --------------------------------------------------------------------------- main


def main(argv: list[str]) -> int:
    check_only = "--check" in argv
    try:
        backlog = json.loads(BACKLOG_JSON.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read {BACKLOG_JSON.name}: {exc}", file=sys.stderr)
        return 1

    errors, warnings = validate(backlog)
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    if errors:
        for error in errors:
            print(f"error: {error}", file=sys.stderr)
        print(f"{len(errors)} error(s); nothing written.", file=sys.stderr)
        return 1

    if not check_only:
        payload = json.dumps(backlog, ensure_ascii=False, indent=1)
        BACKLOG_JS.write_text(f"window.BACKLOG = {payload};\n", encoding="utf-8")
        ROADMAP_MD.write_text(render_roadmap(backlog), encoding="utf-8")
    print(("ok: " if check_only else "built: ") + summary(backlog))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
