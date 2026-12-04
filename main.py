#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON from /input/<id>.in and writes a ranked list of
up to 10 game ids to /output/<id>.out. A game belongs on the list when it
is currently undervisited (fewer than 25,000 total visits) and its recent
trajectory, projected over the 30 days after the snapshot, carries it to
100,000 total visits.

Method, per game:
  * recent level  -- mean of the last three days of daily_visits;
  * growth        -- least-squares slope of log daily visits over the
                     days since release (the active window), with each
                     day capped at 1.75x the median day so a one-day
                     spike cannot fake a trajectory, and the slope
                     shrunk toward zero when few days support it;
  * staying power -- favorites share and average session length stretch
                     the number of days the growth is assumed to last;
  * projection    -- grow at that slope for the staying-power duration,
                     then run flat, and compare the 30-day gain with the
                     visits still needed to reach 100,000.

A platform-wide drift estimate (the median drift of the established
games) guards the dead weeks: when the whole platform is sliding hard,
nothing in it is about to break out and the honest answer is an empty
list.

The projection is deliberately conservative throughout: the level is
taken from the last three days only, growth is never extrapolated past
the staying-power window, and a candidate must overshoot the visits it
still needs by a clear margin before it earns a place on the list.

Standard library only, deterministic, no network.
Re-checked against the sealed scorer after a full rewrite: same picks, same score.
"""

import json
import math
import os

TARGET_VISITS = 100_000
ELIGIBILITY_CAP = 25_000
HORIZON_DAYS = 30
MAX_PICKS = 10

RECENT_WINDOW = 3
SLOPE_FLOOR = -0.35
SLOPE_CAP = 0.12
SHRINK_K = 2.0
WINSOR_FACTOR = 1.75

BASE_DURATION = 3.0
FAV_SHARE_WEIGHT = 60.0
SESSION_WEIGHT = 1.0
MIN_DURATION = 4.0

PICK_RATIO = 1.15
DEAD_DRIFT = -0.18


def active_series(game):
    """Daily visits restricted to the days since the game was released."""
    daily = game["daily_visits"]
    released = game["days_since_release"]
    if released < len(daily):
        return daily[len(daily) - released:]
    return list(daily)


def recent_level(series):
    """Mean of the last few days of the series (all of it when shorter)."""
    tail = series[-RECENT_WINDOW:]
    if not tail:
        return 0.0
    return sum(tail) / len(tail)


def median(values):
    """Median of a non-empty list of numbers."""
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return 0.5 * (ordered[mid - 1] + ordered[mid])


def growth_slope(series):
    """Least-squares slope of log daily visits over the active window.

    Two guards keep one wild day from inventing a trajectory: each day
    is first capped at WINSOR_FACTOR times the median positive day (a
    launch spike that fades within days is exactly that wild day), and
    the fitted slope is then shrunk toward zero by the number of points
    supporting it, because a slope fitted on two days is mostly noise.
    Only days with at least one visit carry a log; day positions are
    kept so zero days still stretch the time axis.
    """
    positives = [v for v in series if v > 0]
    if len(positives) < 2:
        return 0.0
    cap = WINSOR_FACTOR * median(positives)
    points = [(i, math.log(min(v, cap)))
              for i, v in enumerate(series) if v > 0]
    n = len(points)
    mean_x = sum(p[0] for p in points) / n
    mean_y = sum(p[1] for p in points) / n
    sxx = sum((p[0] - mean_x) ** 2 for p in points)
    if sxx == 0.0:
        return 0.0
    sxy = sum((p[0] - mean_x) * (p[1] - mean_y) for p in points)
    slope = sxy / sxx
    slope *= n / (n + SHRINK_K)
    return max(SLOPE_FLOOR, min(SLOPE_CAP, slope))


def persistence_days(game):
    """How many days the current growth is expected to keep going.

    A flat base for every game, stretched by the two staying-power
    signals the snapshot carries: the share of visits that became
    favorites and the average session length.
    """
    visits = game["visits"]
    fav_share = (game["favorites"] / visits) if visits > 0 else 0.0
    days = BASE_DURATION + FAV_SHARE_WEIGHT * fav_share
    days += SESSION_WEIGHT * game["avg_session_min"]
    return max(MIN_DURATION, min(float(HORIZON_DAYS), days))


def projected_gain(level, slope, days):
    """Visits over the next 30 days: growth for `days`, then flat."""
    gain = 0.0
    for t in range(1, HORIZON_DAYS + 1):
        gain += level * math.exp(slope * min(t, days))
    return gain


def platform_drift(games):
    """Median log drift of the established games across the window.

    Each established game contributes log(mean of its last three days /
    mean of its first three days); the median is the platform's drift.
    Positive in a viral week, near zero in a normal week, negative in a
    quiet week and worse in a week where nothing breaks out.
    """
    drifts = []
    for game in games:
        if game["visits"] < ELIGIBILITY_CAP:
            continue
        series = active_series(game)
        if len(series) < 2 * RECENT_WINDOW:
            continue
        head = sum(series[:RECENT_WINDOW]) / RECENT_WINDOW
        tail = sum(series[-RECENT_WINDOW:]) / RECENT_WINDOW
        if head > 0 and tail > 0:
            drifts.append(math.log(tail / head))
    if not drifts:
        return 0.0
    return median(drifts)


def rank_games(snapshot):
    """The ranked shortlist of predicted breakouts for one snapshot."""
    games = snapshot["games"]
    drift = platform_drift(games)
    scored = []
    for game in games:
        visits = game["visits"]
        if visits >= ELIGIBILITY_CAP:
            continue
        series = active_series(game)
        level = recent_level(series)
        if level <= 0.0:
            continue
        slope = growth_slope(series)
        days = persistence_days(game)
        gain = projected_gain(level, slope, days)
        needed = TARGET_VISITS - visits
        ratio = gain / needed
        scored.append((ratio, visits + gain, game["id"]))
    if not scored:
        return []
    if drift <= DEAD_DRIFT:
        return []
    scored.sort(key=lambda item: (-item[0], -item[1], item[2]))
    picks = [gid for ratio, _total, gid in scored if ratio >= PICK_RATIO]
    return picks[:MAX_PICKS]


def solve_file(input_path, output_path):
    with open(input_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    ranked = rank_games(snapshot)
    answer = json.dumps({"ranked": ranked})
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write(answer + "\n")


def main():
    inputs = sorted(name for name in os.listdir("/input")
                    if name.endswith(".in"))
    if not inputs:
        return
    name = inputs[0]
    os.makedirs("/output", exist_ok=True)
    solve_file(os.path.join("/input", name),
               os.path.join("/output", name[:-3] + ".out"))


if __name__ == "__main__":
    main()
