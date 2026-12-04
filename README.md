# Undervisited Radar — Rank the Next Roblox Breakout

![Competition](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)
![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/jakwifiid78-png/janzen-radar/rank.svg)
![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/jakwifiid78-png/janzen-radar/reward.svg)

Entry for the make.fun bounty
[Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

## What it does

`main.py` reads one snapshot JSON from `/input/<id>.in` and writes a ranked
list of up to 10 game ids to `/output/<id>.out`. A game is a predicted
breakout when it is currently undervisited (fewer than 25,000 visits) and is
projected to gain enough visits in the next 30 days to reach 100,000 total.

## Method

For every eligible game the program:

1. Measures the recent level (mean of the last 3 days of `daily_visits`) and
   the log-linear growth slope over the game's active days.
2. Estimates how long the growth can persist, extended by staying-power
   signals: favorites share and average session length.
3. Projects the next 30 days of visits (growth for the estimated duration,
   then flat) and compares the projection with the visits still needed to
   reach 100,000.
4. Detects the week's platform-wide drift from the snapshot itself; in
   dead weeks (no plausible breakout) it answers with an empty list, which
   is the only way to score on a nothing-week.

Games are ranked by projected-to-needed ratio, strongest first. The program
is deterministic, uses only the Python standard library, and needs no
network access.

## Layout

- `main.py` — the entrypoint (Python 3.13, standard library only).
- `LICENSE` — MIT.
