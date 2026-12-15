"""Dead Reckoning random loadout roller — official game data, full point spend."""
from __future__ import annotations

import json
import random
import shutil
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PRESETS = (
    Path.home()
    / "AppData/Roaming/Godot/app_userdata/Dead Reckoning/loadout_presets.json"
)
DEFAULT_CHARTER = "voyage"


def ensure_research_tree() -> None:
    src = ROOT / "_extract" / "game" / "data" / "research_tree.json"
    dst = DATA / "research_tree.json"
    if src.exists() and (not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime):
        shutil.copy2(src, dst)


def load_pool(name: str, cost_index: int = 5) -> list[dict]:
    rows = json.loads((DATA / name).read_text(encoding="utf-8"))
    return [
        {
            "id": row[0],
            "name": row[1],
            "cost": int(row[cost_index])
            if len(row) > cost_index and isinstance(row[cost_index], (int, float))
            else 0,
        }
        for row in rows
    ]


def load_prereqs() -> dict[str, list[str]]:
    tree = json.loads((DATA / "research_tree.json").read_text(encoding="utf-8"))
    launch_ids = {r["id"] for r in load_pool("research.json")}
    return {
        row["id"]: list(row.get("prereq") or [])
        for row in tree
        if row.get("id") in launch_ids
    }


def conflicts(selected: set[str], exclusions: dict) -> bool:
    for key, banned in exclusions.items():
        if key in selected and any(b in selected for b in banned):
            return True
    return False


def can_add(selected: set[str], new_id: str, exclusions: dict) -> bool:
    trial = set(selected)
    trial.add(new_id)
    return not conflicts(trial, exclusions)


def research_closure(
    research_id: str,
    have: set[str],
    prereqs: dict[str, list[str]],
    by_id: dict[str, dict],
) -> list[dict] | None:
    needed: list[str] = []
    stack = [research_id]
    seen: set[str] = set()
    while stack:
        rid = stack.pop()
        if rid in have or rid in seen:
            continue
        if rid not in by_id:
            return None
        seen.add(rid)
        needed.append(rid)
        for pre in prereqs.get(rid, []):
            if pre not in have and pre not in seen:
                stack.append(pre)
    ordered: list[str] = []
    remaining = set(needed)
    while remaining:
        progress = False
        for rid in list(remaining):
            if all(p in have or p in ordered for p in prereqs.get(rid, [])):
                ordered.append(rid)
                remaining.remove(rid)
                progress = True
        if not progress:
            return None
    return [by_id[rid] for rid in ordered]


def roll(
    budget: int,
    pools: dict,
    exclusions: dict,
    prereqs: dict[str, list[str]],
    include_burdens: bool = True,
) -> dict:
    research_by_id = {r["id"]: r for r in pools["research"]}

    for _ in range(800):
        points = budget
        selected: list[str] = []
        selected_set: set[str] = set()
        research_picked: list[dict] = []

        charter = random.choice(pools["charter"])

        if include_burdens:
            burden_n = random.randint(0, min(3, len(pools["burden"])))
            for b in random.sample(pools["burden"], k=burden_n) if burden_n else []:
                if not can_add(selected_set, b["id"], exclusions):
                    continue
                selected.append(b["id"])
                selected_set.add(b["id"])
                points -= b["cost"]

        crew_choices = [
            c
            for c in pools["crew"]
            if can_add(selected_set, c["id"], exclusions) and points - c["cost"] >= 0
        ]
        if not crew_choices:
            continue
        crew = random.choice(crew_choices)
        selected_set.add(crew["id"])
        points -= crew["cost"]

        ship_choices = [
            s
            for s in pools["ship"]
            if can_add(selected_set, s["id"], exclusions) and points - s["cost"] >= 0
        ]
        if not ship_choices:
            continue
        ship = random.choice(ship_choices)
        selected_set.add(ship["id"])
        points -= ship["cost"]

        stuck = False
        while points > 0:
            candidates: list[tuple[list[dict], int]] = []
            for r in pools["research"]:
                if r["id"] in selected_set:
                    continue
                if not can_add(selected_set, r["id"], exclusions):
                    continue
                closure = research_closure(r["id"], selected_set, prereqs, research_by_id)
                if not closure:
                    continue
                trial = set(selected_set)
                cost = 0
                good = True
                for row in closure:
                    if row["id"] in trial:
                        continue
                    if not can_add(trial, row["id"], exclusions):
                        good = False
                        break
                    trial.add(row["id"])
                    cost += row["cost"]
                if not good or cost <= 0 or cost > points:
                    continue
                candidates.append((closure, cost))

            exact = [c for c in candidates if c[1] == points]
            pool = exact or candidates
            if not pool:
                stuck = True
                break
            closure, cost = random.choice(pool)
            for row in closure:
                if row["id"] in selected_set:
                    continue
                selected_set.add(row["id"])
                research_picked.append(row)
            points -= cost

        if stuck or points != 0:
            continue

        livery = random.choice(pools["livery"])
        picks: list[str] = []
        if charter["id"] != DEFAULT_CHARTER:
            picks.append(charter["id"])
        for r in research_picked:
            picks.append(r["id"])
        picks.append(crew["id"])
        picks.append(ship["id"])
        for b in pools["burden"]:
            if b["id"] in selected_set:
                picks.append(b["id"])

        return {
            "charter": charter,
            "crew": crew,
            "ship": ship,
            "research": research_picked,
            "burdens": [b for b in pools["burden"] if b["id"] in selected_set],
            "livery": livery,
            "picks": picks,
            "points_left": points,
        }

    raise RuntimeError("Could not build a legal loadout that spends every point. Try again.")


def _sanitize_doc(doc: dict) -> dict:
    """Mirror the game's LoadoutPresets.read_all() rules so the file stays loadable."""
    presets = list(doc.get("presets") or [])
    seen_names: set[str] = set()
    cleaned = []
    max_num = 0
    for preset in presets:
        if not isinstance(preset, dict):
            continue
        pid = str(preset.get("id") or "")
        name = str(preset.get("name") or "").strip()
        if not pid.startswith("preset_"):
            continue
        try:
            num = int(pid.removeprefix("preset_"))
        except ValueError:
            continue
        if num < 1:
            continue
        max_num = max(max_num, num)
        # Game rejects the whole file on duplicate names (case-insensitive).
        base = name or pid
        candidate = base
        n = 2
        while candidate.lower() in seen_names:
            candidate = f"{base}_{n}"
            n += 1
        preset = dict(preset)
        preset["id"] = f"preset_{num}"
        preset["name"] = candidate[:48]
        preset["commitment"] = str(preset.get("commitment") or "")
        preset["picks"] = [str(x) for x in (preset.get("picks") or [])]
        if "livery" in preset and preset["livery"] is not None:
            preset["livery"] = str(preset["livery"])[:64]
        seen_names.add(candidate.lower())
        cleaned.append(preset)

    next_id = int(doc.get("next_id") or 1)
    next_id = max(next_id, max_num + 1)
    return {"version": 1, "next_id": next_id, "presets": cleaned}


def save_preset(result: dict) -> str:
    PRESETS.parent.mkdir(parents=True, exist_ok=True)
    if PRESETS.exists():
        shutil.copy2(PRESETS, str(PRESETS) + ".bak")
        doc = json.loads(PRESETS.read_text(encoding="utf-8"))
    else:
        doc = {"next_id": 1, "presets": [], "version": 1}

    doc = _sanitize_doc(doc)
    next_id = int(doc["next_id"])
    name = f"random_{next_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    # Guarantee uniqueness against existing names
    existing = {str(p["name"]).lower() for p in doc["presets"]}
    if name.lower() in existing:
        name = f"{name}_{next_id}"
    preset = {
        "commitment": "",
        "id": f"preset_{next_id}",
        "livery": result["livery"]["id"],
        "name": name[:48],
        "picks": result["picks"],
    }
    doc["presets"] = list(doc["presets"]) + [preset]
    doc["next_id"] = next_id + 1
    doc["version"] = 1
    doc = _sanitize_doc(doc)
    PRESETS.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    return name


def load_game_data() -> tuple[dict, dict, dict[str, list[str]], int]:
    ensure_research_tree()
    pools = {
        "charter": [
            {"id": r[0], "name": r[1], "cost": 0}
            for r in json.loads((DATA / "charter.json").read_text(encoding="utf-8"))
        ],
        "crew": load_pool("crew.json"),
        "ship": load_pool("ship.json"),
        "burden": load_pool("burdens.json"),
        "research": load_pool("research.json"),
        "livery": json.loads((DATA / "ship_liveries.json").read_text(encoding="utf-8"))[
            "liveries"
        ],
    }
    exclusions = json.loads((DATA / "cross_exclusions.json").read_text(encoding="utf-8"))
    prereqs = load_prereqs()
    budget = int(json.loads((DATA / "endowment.json").read_text(encoding="utf-8")))
    return pools, exclusions, prereqs, budget


def format_result(name: str, result: dict, budget: int) -> str:
    def label(item: dict) -> str:
        return item.get("name") or item.get("id")

    return "\n".join(
        [
            f"Saved: {name}",
            "",
            f"Charter: {label(result['charter'])}",
            f"Crew: {label(result['crew'])}",
            f"Ship: {label(result['ship'])}",
            "Research: "
            + (
                ", ".join(label(r) for r in result["research"])
                if result["research"]
                else "(none)"
            ),
            "Burdens: "
            + (
                ", ".join(label(b) for b in result["burdens"])
                if result["burdens"]
                else "(none)"
            ),
            f"Livery: {label(result['livery'])}",
            f"Points used: {budget - result['points_left']} / {budget}",
            "",
            "If missing in-game: leave outfitting or restart, then open SAVED LOADOUTS.",
        ]
    )


def generate(include_burdens: bool, quiet: bool) -> int:
    pools, exclusions, prereqs, budget = load_game_data()
    result = roll(budget, pools, exclusions, prereqs, include_burdens=include_burdens)
    name = save_preset(result)
    text = format_result(name, result, budget)
    if quiet:
        print(text)
    else:
        messagebox.showinfo("Loadout ready", text)
    return 0


def run_gui() -> int:
    root = tk.Tk()
    root.title("Dead Reckoning — Random Loadout")
    root.geometry("420x160")
    root.resizable(False, False)

    frm = ttk.Frame(root, padding=16)
    frm.pack(fill=tk.BOTH, expand=True)

    include_burdens = tk.BooleanVar(value=True)
    ttk.Checkbutton(
        frm,
        text="Include burdens (random)",
        variable=include_burdens,
    ).pack(anchor="w", pady=(0, 12))

    ttk.Label(
        frm,
        text="Unchecked = no burdens. Everything else stays fully random.",
        wraplength=380,
    ).pack(anchor="w", pady=(0, 16))

    def do_roll():
        try:
            generate(include_burdens.get(), quiet=False)
        except Exception as exc:
            messagebox.showerror("Roll failed", str(exc))

    ttk.Button(frm, text="Generate loadout", command=do_roll).pack(fill=tk.X)
    root.mainloop()
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not DATA.is_dir():
        messagebox.showerror("Loadout roller", f"Missing data folder:\n{DATA}")
        return 1

    quiet = "--quiet" in argv
    include = "--no-burdens" not in argv
    if "--no-burdens" in argv:
        include = False
    if "--burdens" in argv:
        include = True

    if quiet or "--cli" in argv:
        return generate(include, quiet=True)

    return run_gui()


if __name__ == "__main__":
    sys.exit(main())
