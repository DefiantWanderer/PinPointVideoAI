"""The shot-analysis functions: plain Python, no AI."""

import json
import math
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "data" / "shots.json"

POINTS = ("laydown", "arrow", "entry")
TARGET_FIELDS = tuple(f"target_{p}" for p in POINTS)
NUMERIC_FIELDS = (
    "pins_standing_start", "pins_standing_end",
    "laydown_board", "arrow_board", "entry_board",
    "target_laydown", "target_arrow", "target_entry",
    "ball_speed_mph",
)


class DataError(Exception):
    """The shot data file is missing or unusable."""


# Read and validate the shot list, raising DataError with a readable message if anything is wrong.
def load_shots():
    try:
        shots = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise DataError(f"The shot data file is missing (expected at data/{DATA_FILE.name}).")
    except (OSError, UnicodeDecodeError) as e:
        raise DataError(f"The shot data file could not be read: {e}")
    except json.JSONDecodeError as e:
        raise DataError(f"The shot data file is not valid JSON (line {e.lineno}: {e.msg}).")

    if not isinstance(shots, list):
        raise DataError("The shot data file must contain a JSON list of shots.")
    for position, shot in enumerate(shots, start=1):
        if not isinstance(shot, dict):
            raise DataError(f"Shot #{position} in the data file is not a JSON object.")
        missing = [f for f in ("id", "video", *NUMERIC_FIELDS) if f not in shot]
        if missing:
            raise DataError(f"Shot #{position} in the data file is missing: {', '.join(missing)}.")
        for field in NUMERIC_FIELDS:
            value = shot[field]
            if value is None and field in TARGET_FIELDS:
                continue  # A shot may have been recorded without a target.
            if type(value) not in (int, float) or not math.isfinite(value):
                raise DataError(f"Shot #{position} in the data file has a non-numeric {field}.")
        if not isinstance(shot["video"], str):
            raise DataError(f"Shot #{position} in the data file has a video value that is not a filename.")
    return shots


# Return True if a target was recorded at all three points, which is needed to measure a miss.
def has_targets(shot):
    return all(shot[field] is not None for field in TARGET_FIELDS)


# Return how far one shot missed each target in boards (actual minus target, so the sign is kept).
def shot_misses(shot):
    return {p: round(shot[f"{p}_board"] - shot[f"target_{p}"], 1) for p in POINTS}


# Return a shot with its per-target misses and its total absolute miss added.
def with_misses(shot):
    if not has_targets(shot):
        return {**shot, "misses": None, "total_miss": None}
    misses = shot_misses(shot)
    return {**shot, "misses": misses, "total_miss": round(sum(abs(m) for m in misses.values()), 1)}


# Return the min, max and average signed miss at each target, over shots that started with 10 pins.
def get_accuracy():
    first_balls = [s for s in load_shots() if s["pins_standing_start"] == 10 and has_targets(s)]
    if not first_balls:
        return {"shot_count": 0}
    result = {"shot_count": len(first_balls)}
    for point in POINTS:
        misses = [shot_misses(s)[point] for s in first_balls]
        result[point] = {
            "min": min(misses),
            "max": max(misses),
            "avg": round(sum(misses) / len(misses), 1),
        }
    return result


# Return the n shots with the largest combined miss across all three targets, worst first.
def get_worst_shots(n=3):
    measurable = map(with_misses, filter(has_targets, load_shots()))
    ranked = sorted(measurable, key=lambda s: s["total_miss"], reverse=True)
    return ranked[:max(n, 0)]


# Return the n shots with the smallest combined miss across all three targets, best first.
def get_best_shots(n=3):
    measurable = map(with_misses, filter(has_targets, load_shots()))
    ranked = sorted(measurable, key=lambda s: s["total_miss"])
    return ranked[:max(n, 0)]


# Return every shot that started with 10 pins standing and ended with none.
def get_strike_shots():
    return [
        with_misses(s) for s in load_shots()
        if s["pins_standing_start"] == 10 and s["pins_standing_end"] == 0
    ]


# Return strike and spare percentages, the range of boards used by first balls, and average ball speeds.
def get_stats():
    data = load_shots()
    first = [s for s in data if s["pins_standing_start"] == 10]
    spares = [s for s in data if 0 < s["pins_standing_start"] < 10]

    def summary(group):
        made = sum(s["pins_standing_end"] == 0 for s in group)
        return {
            "attempts": len(group),
            "made": made,
            "percentage": round(100 * made / len(group), 1) if group else None,
            "avg_speed_mph": round(sum(s["ball_speed_mph"] for s in group) / len(group), 1) if group else None,
        }

    # Boards are numbered from the right, so the highest board is the furthest left.
    path = {
        p: {"left": max(s[f"{p}_board"] for s in first), "right": min(s[f"{p}_board"] for s in first)}
        for p in POINTS
    } if first else None
    return {"strikes": summary(first), "spares": summary(spares), "ball_path": path}


# Return every spare attempt (fewer than 10 pins standing at the start), converted or not.
def get_spare_shots():
    return [with_misses(s) for s in load_shots() if 0 < s["pins_standing_start"] < 10]
