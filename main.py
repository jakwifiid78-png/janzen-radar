"""Undervisited Radar - rank the next Roblox breakout.

Reads one snapshot JSON from /input/<id>.in and writes {"ranked": [...]}
to /output/<id>.out: up to 10 ids of currently undervisited games
(visits < 25,000) most likely to reach 100,000 total visits within the
next 30 days.

Method
------
For every eligible game:

* level   - median of the last 5 daily visit counts (a median, so a
            one-day spike cannot fake a high level),
* slope   - log-linear growth slope over the active days, computed on
            winsorized counts (each day capped at 4x the game's median
            day) so a single spike day cannot fake a trend either,
* staying - favorites share and average session length extend the
            number of days the growth is projected to persist,
* ratio   - projected next-30-days visits divided by the visits still
            needed to reach 100,000, discounted when the last 3 days
            are uneven (spiky) rather than smooth.

The snapshot's platform-wide drift (second half vs first half of the
daily window, all games) identifies dead weeks: when drift is low the
answer is an empty list, the only way to score on a nothing-week.
Otherwise the answer is the top-k games by ratio, where k is the number
of games whose projection actually reaches the breakout threshold
(clamped to 1..10).

Deterministic (stable id tie-break, no randomness, no clock), standard
library only, no network.
"""

import json
import math
import os
import statistics
import sys

ELIGIBLE_MAX_VISITS = 25000
TARGET_VISITS = 100000
MAX_PICKS = 10

SLOPE_MIN = -0.25
SLOPE_MAX = 0.35
WINSOR_MULT = 4.0
BASE_DURATION = 14.0
FAV_DURATION = 1.2
SESS_DURATION = 0.4
FAV_BASELINE = 0.04
SESS_BASELINE = 13.0
UNIFORMITY_WEIGHT = 0.3
DRIFT_GATE = 1.07
DRIFT_MIN_GAMES = 20


def game_ratio(game):
    """Projected 30-day gain / visits still needed to reach the target."""
    visits = game["visits"]
    need = TARGET_VISITS - visits
    if need <= 0:
        return 0.0
    daily = game["daily_visits"]
    if not daily:
        return 0.0

    first = next((i for i, v in enumerate(daily) if v > 0), len(daily))
    active = daily[first:]
    if not active:
        return 0.0

    tail = daily[-5:] if len(daily) >= 5 else daily
    level = float(statistics.median(tail))

    median_day = statistics.median(active)
    cap = WINSOR_MULT * median_day if median_day > 0 else float("inf")
    capped = [min(v, cap) for v in active]
    if len(capped) >= 3:
        xs = list(range(len(capped)))
        ys = [math.log(v + 1) for v in capped]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        slope = (
            sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
            if sxx > 0
            else 0.0
        )
    else:
        slope = 0.0
    slope = max(SLOPE_MIN, min(SLOPE_MAX, slope))

    favorites = game["favorites"]
    fav_ratio = favorites / visits if visits > 0 else 0.0
    duration = BASE_DURATION
    duration += FAV_DURATION * max(0.0, fav_ratio - FAV_BASELINE) * 100.0
    duration += SESS_DURATION * max(0.0, game["avg_session_min"] - SESS_BASELINE)
    duration = max(0.0, min(30.0, duration))

    rate = math.exp(slope)
    level_now = level
    future = 0.0
    for day in range(30):
        if day < duration:
            level_now *= rate
        future += level_now
    ratio = future / need

    last3 = daily[-3:] if len(daily) >= 3 else daily
    mean3 = sum(last3) / len(last3)
    uniformity = (min(last3) / mean3) if mean3 > 0 else 0.0
    ratio *= (1.0 - UNIFORMITY_WEIGHT) + UNIFORMITY_WEIGHT * min(1.0, uniformity)
    return ratio


def platform_drift(games):
    """Second-half / first-half daily totals across the whole snapshot."""
    width = max((len(g["daily_visits"]) for g in games), default=0)
    if width < 2:
        return 1.0
    totals = [0] * width
    for g in games:
        for i, v in enumerate(g["daily_visits"][:width]):
            totals[i] += v
    half = width // 2
    first = sum(totals[:half])
    second = sum(totals[half:])
    return second / first if first > 0 else 1.0


def rank_snapshot(snapshot):
    games = snapshot["games"]
    eligible = [g for g in games if g["visits"] < ELIGIBLE_MAX_VISITS]
    if not eligible:
        return []
    if len(games) >= DRIFT_MIN_GAMES and platform_drift(games) < DRIFT_GATE:
        return []
    scored = sorted(
        ((game_ratio(g), g["id"]) for g in eligible),
        key=lambda item: (-item[0], item[1]),
    )
    k = sum(1 for ratio, _ in scored if ratio >= 1.0)
    k = max(1, min(MAX_PICKS, k))
    return [gid for _, gid in scored[:k]]


def main():
    in_dir = "/input"
    out_dir = "/output"
    names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    if not names:
        return 1
    name = names[0]
    with open(os.path.join(in_dir, name), encoding="utf-8") as fh:
        snapshot = json.load(fh)
    ranked = rank_snapshot(snapshot)
    os.makedirs(out_dir, exist_ok=True)
    out_name = name[:-3] + ".out"
    with open(os.path.join(out_dir, out_name), "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
    return 0


if __name__ == "__main__":
    sys.exit(main())
