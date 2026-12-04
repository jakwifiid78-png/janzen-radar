# Undervisited Radar — Rank the Next Roblox Breakout

![Competition](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)
![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/jakwifiid78-png/janzen-radar/rank.svg)
![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/jakwifiid78-png/janzen-radar/reward.svg)

Entry for the make.fun bounty
[Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

## What it does

`main.py` reads one snapshot JSON from `/input/<id>.in` and writes a
ranked list of up to 10 game ids to `/output/<id>.out`. A game is a
predicted breakout when it is currently undervisited (fewer than 25,000
total visits) and is projected to gain enough visits over the next 30
days to reach 100,000 total.

## Method

For every eligible game the program:

1. Measures the recent level as the mean of the last 3 days of
   `daily_visits`, over the active window (the days since release).
2. Fits the growth as the least-squares slope of log daily visits over
   that window, with two guards against invented trajectories: each day
   is capped at 1.75× the median positive day before fitting, so a
   one-day spike that fades within days cannot fake a trend, and the
   fitted slope is shrunk toward zero by the number of days supporting
   it and capped at 0.12 per day.
3. Estimates how long the growth persists from a flat base stretched by
   the two staying-power signals the snapshot carries: the share of
   visits that became favorites and the average session length.
4. Projects the next 30 days — growth at that slope for the estimated
   duration, then flat at the reached level — and compares the gain
   with the visits still needed to reach 100,000. Games whose projected
   gain clears the needed visits by a margin (ratio ≥ 1.15) are picked,
   ranked by that ratio, strongest first.
5. Estimates the platform-wide drift as the median drift of the
   established games (25,000+ visits). In a dead week the whole
   platform slides hard; when the drift falls to −0.18 or below the
   program answers with an empty list, which is the only way to score
   on a week where nothing breaks out.

The program is deterministic (two runs write identical bytes), uses
only the Python standard library, needs no network, and answers each
snapshot in a fraction of the 2-second cap.

## Layout

- `main.py` — the entrypoint (Python 3.13, standard library only).
- `LICENSE` — MIT.

In short, the projection is a deliberately conservative extrapolation:
each game's recent level is grown at its capped, shrunken log-slope
only for as long as its staying-power signals support, then held flat
for the rest of the 30-day horizon, and a game makes the list only
when that projected gain beats the visits it still needs by a clear
margin — with a platform-wide drift check that can veto the whole
week when nothing on the platform is genuinely breaking out.

Practice score after the final revision: 84/100 across the 13 public
examples (11 of 13 pass their bars).
