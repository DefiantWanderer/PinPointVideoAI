"""Quick check of the four functions against data/shots.json. Run: python test_shots.py"""

import shots


# Run each function, print its result, and assert the basic properties it must have.
def main():
    data = shots.load_shots()
    print(f"Loaded {len(data)} shots")

    accuracy = shots.get_accuracy()
    print(f"\nAccuracy over {accuracy['shot_count']} shots with 10 pins standing:")
    for point in shots.POINTS:
        stats = accuracy[point]
        print(f"  {point:8} min {stats['min']:+5.1f}  max {stats['max']:+5.1f}  avg {stats['avg']:+5.1f}")
        assert stats["min"] <= stats["avg"] <= stats["max"]

    worst = shots.get_worst_shots()
    best = shots.get_best_shots()
    strikes = shots.get_strike_shots()
    spares = shots.get_spare_shots()
    for title, group in (("Worst", worst), ("Best", best), ("Strikes", strikes), ("Spares", spares)):
        print(f"\n{title}:")
        for s in group:
            miss = "no target" if s["total_miss"] is None else f"{s['total_miss']:5.1f}"
            print(f"  #{s['id']}  total miss {miss}  {s['video']}")

    totals = sorted(shots.with_misses(s)["total_miss"] for s in data if shots.has_targets(s))
    first_totals = sorted(shots.with_misses(s)["total_miss"] for s in data
                          if shots.has_targets(s) and s["pins_standing_start"] == 10)
    assert all(s["pins_standing_start"] == 10 for s in worst)
    assert [s["total_miss"] for s in worst] == first_totals[::-1][:3]
    assert [s["total_miss"] for s in best] == totals[:3]
    assert all(s["pins_standing_start"] == 10 and s["pins_standing_end"] == 0 for s in strikes)
    assert all(0 < s["pins_standing_start"] < 10 for s in spares)
    stats = shots.get_stats()
    print(f"\nStats: {stats}")
    assert stats["strikes"]["made"] == len(strikes)
    assert stats["spares"]["attempts"] == len(spares)
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
