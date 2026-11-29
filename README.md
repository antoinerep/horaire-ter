# Lyon ↔ Le Puy realtime delays

Captures realtime train arrivals and departures on the Lyon Part-Dieu ↔
Saint-Étienne Châteaucreux ↔ Le Puy-en-Velay axes (TER lines C18 + P28) from
the SNCF / Navitia API. Runs every 2 hours via GitHub Actions and commits
observations back to this repo.

## Why every 2 hours?

The SNCF API only retains the `realtime` freshness flag for a few hours after
a train has run. Beyond that, the API falls back to `base_schedule`, hiding any
delay that actually occurred. Frequent polling catches every train while its
realtime status is still exposed.

## Setup

1. **Get a token** at https://numerique.sncf.com/startup/api/token-developpeur/
   (free, 5 000 req/day).
2. **Push this repo to GitHub** (public repo → unlimited Actions minutes).
3. **Add the secret** in repo Settings → Secrets and variables → Actions:
   - Name: `SNCF_API_KEY`
   - Value: your token
4. **Trigger a first run** manually via Actions → workflow_dispatch with
   `backfill=true` to seed the current day.

## Alerting

Three layers, all optional and independent:

1. **GitHub email on failure** (default). Enable in
   https://github.com/settings/notifications → Actions. Catches Python
   exceptions, persistent HTTP errors, push conflicts.
2. **Silent-failure detection** (built into `collect.py`). If a run makes API
   calls but the API returns zero events during operational hours
   (05:00-23:00 Paris), the script exits non-zero so the workflow fails and
   layer 1 fires. Catches the case where the API is reachable but stale or
   the quota is silently exhausted.
3. **Heartbeat to healthchecks.io** (optional). Create a free check at
   https://healthchecks.io with a 2-hour schedule + 1-hour grace, then add
   its ping URL as a GitHub Secret `HEALTHCHECKS_URL`. The workflow pings
   on success and `/fail` on error. Healthchecks notifies you (email /
   Slack / Discord / SMS) if no ping arrives in time — catches GitHub
   Actions itself being unavailable.
4. **Stalled-collection alert** (built into `analyze.py`, daily). If no
   collection run landed for more than 6 h, `STATS.md` gets a warning banner
   and the `analyze` workflow ends red → layer 1 fires. Catches a collector
   that fails without anyone noticing (e.g. the 2026-11-24 SNCF id change).

## Output

`data/YYYY-MM-DD.jsonl.gz` — one gzipped JSON-lines file per day. Each row:

```json
{
  "run_ts": "2026-06-24T10:00:00+00:00",
  "vj_id": "vehicle_journey:SNC:FR:ServiceJourney::SN890300FERRE_13529703@2026-06-24",
  "train_name": "890300",
  "line_name": "TER",
  "line_code": "C18",
  "direction": "Saint-Étienne Châteaucreux",
  "stop_id": "stop_area:SNC:FR::LMU:6af3bc70-cb0a-11e8-8bfa-f784c1c7c611:",
  "stop_name": "Lyon Part Dieu",
  "kind": "dep",
  "base_dt": "2026-06-24T07:12:00",
  "realtime_dt": "2026-06-24T07:14:00",
  "delay_sec": 120,
  "freshness": "realtime"
}
```

Since 2026-11-24 the SNCF API is fed by NeTEx/SIRI: ids changed (see
`LEGACY_STOP_IDS` in `analyze.py` for the old → new stop mapping, applied
when reading history). NeTEx vj ids carry no date, so `collect.py` appends
`@YYYY-MM-DD`. Delay causes now come from the SIRI SX passenger-information
feed (transport.data.gouv.fr), matched by train number and date.

Re-runs append new observations and refresh existing rows when a `base_schedule`
entry is later upgraded to `realtime`.

## Stops covered

35 stops covering the Lyon ↔ Saint-Étienne ↔ Le Puy train axes (C18 + P28)
plus connecting bus origins at Saint-Étienne Châteaucreux Gare Routière and
the two extra Le Puy stops on lines P37 (toward Clermont-Ferrand) and P85
(toward Brioude). Refresh with `python collect.py --refresh-stops`.

## Quota

35 stops × 2 endpoints (departures + arrivals) × 12 runs/day ≈ 840 calls/day.
Quota is 5 000/day → comfortable margin.

## Analysis & reporting

The daily `analyze` workflow runs, in order:

1. **`trains.py`** — consolidates raw observations into
   `data/trains.csv.gz` (one row per axis train per day: line, direction,
   departure time, delay at the last observed stop, max delay, cancellation,
   substitute wait, cause), `data/days.csv` (collection quality per day,
   connections) and `data/segments.csv` (delay gained between consecutive
   stops, per month). A day is **complete** with ≥ 8 collection runs and
   ≥ 70 % of the trains seen on similar days; incomplete days are excluded
   from every aggregate and flagged in reports.
2. **`report.py`** — `reports/AAAA-MM.md` (one per month),
   `reports/bilan-AAAA.md` (yearly review) and `docs/index.html` (dashboard published at https://antoinerep.github.io/horaire-ter/,
   GitHub Pages ready: Settings → Pages → `main` / `docs`). Fetches daily
   weather at Saint-Étienne (Open-Meteo) and the official monthly TER AURA
   regularity (SNCF open data) as a benchmark; both cached in `data/`.
3. **`analyze.py`** — short `STATS.md` (last 24 h, last 7 days, month to
   date) and `DETAIL.md`.

Definitions: a train is **late** when it arrives with **≥ 5 min** delay
(SNCF announces delays rounded to 5 min); **regularity** = on-time trains /
trains that ran, like the official SNCF figure; cancellations are counted
separately and, for the passenger view, valued at the wait until the next
train in the same direction.

**Abnormal days are detected automatically** (`data/anomalies.json`): share
of disrupted trains ≥ 2× the median of the previous 28 complete days and
≥ +10 points, described with the causes collected for those trains.
`events.json` only holds context the data cannot provide (weather, announced
strikes, works) and **series breaks** (API change, yearly timetable change).

Ad-hoc queries with DuckDB:

```sql
-- regularity per month and line
SELECT month, line,
       round(100 * avg(CASE WHEN delay_term_min < 5 THEN 1 ELSE 0 END), 1) AS regularity
FROM 'data/trains.csv.gz' t JOIN 'data/days.csv' d USING (date)
WHERE d.complete = 1 AND t.cancelled = 0
GROUP BY ALL ORDER BY ALL;
```
