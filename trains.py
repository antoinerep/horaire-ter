"""Consolidate the raw per-day observations into analysis-ready tables.

Outputs (all regenerated from data/*.jsonl.gz on each run):

- data/trains.csv.gz  one row per axis train per day (the base for every
                      monthly / yearly indicator; query it with DuckDB:
                      ``duckdb -c "SELECT * FROM 'data/trains.csv.gz'"``)
- data/days.csv       one row per day: collection quality + connections
- data/segments.csv   delay gained between consecutive stops, per month

Definitions
- delay_term_min : delay at the last stop observed on the axis (≈ terminus,
                   closest to the official SNCF regularity measure)
- delay_max_min  : worst arrival delay observed along the journey
- substitute_min : for a cancelled train, wait until the next train of the
                   same direction (what a passenger actually lost)
- complete       : the day had enough collection runs and enough trains
                   compared with similar days; incomplete days are excluded
                   from aggregates and flagged in reports.
"""

from __future__ import annotations

import csv
import gzip
import json
import pathlib
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import median

import analyze as A

DATA_DIR = pathlib.Path("data")
TRAINS_FILE = DATA_DIR / "trains.csv.gz"
DAYS_FILE = DATA_DIR / "days.csv"
SEGMENTS_FILE = DATA_DIR / "segments.csv"
EVENTS_FILE = pathlib.Path("events.json")
ANOMALIES_FILE = DATA_DIR / "anomalies.json"

# Automatic anomaly detection: a day is abnormal when its share of disrupted
# trains is ≥ FACTOR × the median of the previous BASELINE_DAYS complete days
# AND at least MIN_POINTS above it (avoids flagging 2 % → 5 % on quiet days).
ANOMALY_BASELINE_DAYS = 28
ANOMALY_FACTOR = 2.0
ANOMALY_MIN_POINTS = 10.0
ANOMALY_MIN_TRAINS = 20

# A day is "complete" with at least this many collection runs (12 expected,
# every 2 h) and at least this share of the trains seen on similar days.
MIN_RUNS = 8
MIN_TRAIN_RATIO = 0.7
SIMILAR_DAYS_WINDOW = 14  # ± days used to compute the expected train count

HUB_NAMES = {"lyon": "Lyon", "ste": "St-Étienne", "lepuy": "Le Puy"}

TRAIN_FIELDS = [
    "date", "month", "day_type", "weekday", "train", "line", "direction",
    "dep_time", "hour", "origin", "terminus", "cancelled", "realtime_seen",
    "delay_term_min", "delay_max_min", "substitute_min", "effect", "reason",
]
DAY_FIELDS = [
    "date", "day_type", "runs", "trains", "trains_realtime", "cancelled",
    "expected_trains", "complete", "conn_n", "conn_missed",
    "ll_n", "ll_missed", "ll_over5", "ll_over15", "events",
]
SEGMENT_FIELDS = ["month", "from_stop", "to_stop", "n", "mean_gain_min", "share_gain5"]


def load_events(include_auto: bool = True) -> list[dict]:
    """Hand-written events (events.json) + anomalies detected from the data
    (data/anomalies.json, rebuilt by this script)."""
    events = []
    if EVENTS_FILE.exists():
        events += json.loads(EVENTS_FILE.read_text(encoding="utf-8")).get("events", [])
    if include_auto and ANOMALIES_FILE.exists():
        events += json.loads(ANOMALIES_FILE.read_text(encoding="utf-8"))
    return sorted(events, key=lambda e: e["date"])


def detect_anomalies(trains: list[dict], days: list[dict]) -> list[dict]:
    """Flag complete days whose share of disrupted trains (late ≥ 5 min or
    cancelled) is far above the usual level, and describe them with the
    causes collected for those trains. No hand-written input needed."""
    by_day: dict[str, list[dict]] = defaultdict(list)
    for t in trains:
        by_day[t["date"]].append(t)

    def rate(rs: list[dict]) -> float:
        bad = sum(1 for t in rs if t["cancelled"] or (t["delay_term_min"] != "" and t["delay_term_min"] >= 5))
        return bad / len(rs) * 100 if rs else 0.0

    complete = [d["date"] for d in days if d["complete"]]
    out: list[dict] = []
    for i, day in enumerate(complete):
        rs = by_day[day]
        if len(rs) < ANOMALY_MIN_TRAINS:
            continue
        history = [rate(by_day[x]) for x in complete[max(0, i - ANOMALY_BASELINE_DAYS):i]]
        if len(history) < 7:
            continue
        base = median(history)
        r = rate(rs)
        if r < max(ANOMALY_FACTOR * base, base + ANOMALY_MIN_POINTS):
            continue
        cancelled = [t for t in rs if t["cancelled"]]
        late = [t for t in rs if not t["cancelled"] and t["delay_term_min"] != "" and t["delay_term_min"] >= 5]
        disrupted = cancelled + late
        causes = Counter(t["reason"] for t in disrupted if t["reason"])
        lines = Counter(t["line"] for t in disrupted)
        unexplained = sum(1 for t in disrupted if not t["reason"])
        plural = lambda n: f"{n} train{'s' if n > 1 else ''}"  # noqa: E731
        if causes and causes.most_common(1)[0][1] >= unexplained:
            top, n_top = causes.most_common(1)[0]
            cause_txt = f"motif principal : « {top} » ({plural(n_top)})"
            short = top[:40]
        elif causes:
            top, n_top = causes.most_common(1)[0]
            cause_txt = (f"motif non communiqué pour la plupart des trains ; motif le plus cité : "
                         f"« {top} » ({plural(n_top)})")
            short = "motif non communiqué"
            unexplained = 0  # already said
        else:
            cause_txt = "aucun motif communiqué par la SNCF"
            short = "motif non communiqué"
        out.append({
            "date": day,
            "kind": "anomalie",
            "short": f"⚠ {short}",
            "long": (
                f"Journée anormale détectée automatiquement : {len(cancelled)} trains supprimés et "
                f"{len(late)} en retard ≥ 5 min sur {len(rs)} ({r:.0f} % perturbés, habituel ≈ {base:.0f} %). "
                f"{cause_txt[0].upper() + cause_txt[1:]}"
                + (f", {plural(unexplained)} sans motif" if causes and unexplained else "")
                + f". Lignes touchées : {', '.join(f'{k} ({v})' for k, v in lines.most_common())}."
            ),
        })
    return out


def events_on(day: str, events: list[dict]) -> list[dict]:
    return [e for e in events if e["date"] <= day <= e.get("end", e["date"])]


def hub_of(stop_id: str) -> str | None:
    if stop_id in A.LYON_STOPS:
        return "lyon"
    if stop_id == A.STE_HUB:
        return "ste"
    if stop_id == A.LE_PUY:
        return "lepuy"
    return None


def direction_of(stops: list[dict]) -> str:
    seq: list[str] = []
    for s in stops:
        h = hub_of(s["stop_id"])
        if h and (not seq or seq[-1] != h):
            seq.append(h)
    if len(seq) < 2:
        return "?"
    return f"{HUB_NAMES[seq[0]]} → {HUB_NAMES[seq[-1]]}"


def stop_delays(stops: list[dict]) -> list[tuple[str, int]]:
    """Ordered (stop_name, delay_sec) along the journey, one value per stop
    (arrival delay preferred, else departure)."""
    by_stop: dict[str, dict] = {}
    order: list[str] = []
    for s in stops:
        sid = s["stop_id"]
        if sid not in by_stop:
            order.append(sid)
            by_stop[sid] = {"name": s.get("stop_name", "?"), "arr": None, "dep": None}
        if s.get("delay_sec") is not None and not s.get("cancelled"):
            by_stop[sid][s["kind"]] = s["delay_sec"]
    out = []
    for sid in order:
        v = by_stop[sid]
        d = v["arr"] if v["arr"] is not None else v["dep"]
        if d is not None:
            out.append((v["name"], d))
    return out


def load_day(path: pathlib.Path) -> tuple[list[dict], int]:
    rows: list[dict] = []
    runs: set[str] = set()
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            row = json.loads(line)
            runs.add(row.get("run_ts", "")[:13])
            if row.get("line_name") not in A.RELEVANT_LINES:
                continue
            rows.append(A.normalize_row(row))
    return rows, len(runs)


def process_day(day: str, rows: list[dict]) -> tuple[list[dict], dict, list[tuple]]:
    journeys = A.build_journeys(rows)
    journeys = {vj: s for vj, s in journeys.items() if A.is_on_axis(s)}
    trains: list[dict] = []
    segments: list[tuple] = []
    d = date.fromisoformat(day)
    for vj, stops in journeys.items():
        cancelled = A.is_origin_cancelled(stops)
        sched = A.origin_scheduled_dt(stops)
        effect, reason = A.train_reason(stops)
        arr = [s for s in stops if s["kind"] == "arr"]
        last = arr[-1] if arr else stops[-1]
        term = last.get("delay_sec")
        mx = A.max_arrival_delay(stops)
        sub = A.substitute_delay_sec(stops, journeys) if cancelled else None
        trains.append({
            "date": day,
            "month": day[:7],
            "day_type": A.day_type(day),
            "weekday": d.isoweekday(),
            "train": A.train_label(stops),
            "line": A.train_line(stops),
            "direction": direction_of(stops),
            "dep_time": sched.strftime("%H:%M") if sched else "",
            "hour": sched.hour if sched else "",
            "origin": A.origin_stop_name(stops),
            "terminus": last.get("stop_name", ""),
            "cancelled": int(cancelled),
            "realtime_seen": int(any(s.get("freshness") == "realtime" for s in stops)),
            "delay_term_min": "" if cancelled or term is None else round(max(0, term) / 60, 1),
            "delay_max_min": "" if cancelled or mx is None else round(max(0, mx) / 60, 1),
            "substitute_min": "" if sub is None else round(max(0, sub) / 60, 1),
            "effect": effect,
            "reason": reason,
        })
        if not cancelled:
            sd = stop_delays(stops)
            for (a_name, a_d), (b_name, b_d) in zip(sd, sd[1:]):
                segments.append((day[:7], a_name, b_name, b_d - a_d))

    conns = A.find_all_connections_at_ste(journeys)
    ll = A.lyon_lepuy_journeys(conns)
    day_row = {
        "date": day,
        "day_type": A.day_type(day),
        "trains": len(trains),
        "trains_realtime": sum(t["realtime_seen"] for t in trains),
        "cancelled": sum(t["cancelled"] for t in trains),
        "conn_n": len(conns),
        "conn_missed": sum(1 for c in conns if c["missed"]),
        "ll_n": len(ll),
        "ll_missed": sum(1 for j in ll if j["missed"]),
        "ll_over5": sum(1 for j in ll if j["total_delay_sec"] >= A.DELAY_THRESHOLD_SEC),
        "ll_over15": sum(1 for j in ll if j["total_delay_sec"] >= 900),
    }
    return trains, day_row, segments


def flag_completeness(days: list[dict]) -> None:
    by_date = {d["date"]: d for d in days}
    for d in days:
        ref = date.fromisoformat(d["date"])
        similar = [
            o["trains"]
            for k in range(-SIMILAR_DAYS_WINDOW, SIMILAR_DAYS_WINDOW + 1)
            if k
            and (o := by_date.get((ref + timedelta(days=k)).isoformat()))
            and o["day_type"] == d["day_type"]
            and o["runs"] >= MIN_RUNS
        ]
        expected = round(median(similar)) if similar else d["trains"]
        d["expected_trains"] = expected
        d["complete"] = int(d["runs"] >= MIN_RUNS and d["trains"] >= MIN_TRAIN_RATIO * expected)


def build() -> tuple[list[dict], list[dict], list[dict]]:
    events = load_events(include_auto=False)
    all_trains: list[dict] = []
    days: list[dict] = []
    seg_acc: dict[tuple, list[int]] = defaultdict(list)
    for f in sorted(DATA_DIR.glob("????-??-??.jsonl.gz")):
        day = f.name[:10]
        rows, runs = load_day(f)
        if not rows:
            continue
        trains, day_row, segments = process_day(day, rows)
        day_row["runs"] = runs
        day_row["events"] = "; ".join(e["short"] for e in events_on(day, events))
        all_trains.extend(trains)
        days.append(day_row)
        for month, a, b, gain in segments:
            seg_acc[(month, a, b)].append(gain)
    flag_completeness(days)
    anomalies = detect_anomalies(all_trains, days)
    by_date = {d["date"]: d for d in days}
    for a in anomalies:
        d = by_date[a["date"]]
        d["events"] = "; ".join(x for x in (d["events"], a["short"]) if x)
    ANOMALIES_FILE.write_text(json.dumps(anomalies, ensure_ascii=False, indent=1), encoding="utf-8")

    # Segments: only keep complete days would need per-day keys; segments are
    # robust to partial days (they compare two stops of the same train).
    seg_rows = []
    for (month, a, b), gains in sorted(seg_acc.items()):
        if len(gains) < 5:
            continue
        seg_rows.append({
            "month": month,
            "from_stop": a,
            "to_stop": b,
            "n": len(gains),
            "mean_gain_min": round(sum(gains) / len(gains) / 60, 2),
            "share_gain5": round(sum(1 for g in gains if g >= 300) / len(gains), 4),
        })
    return all_trains, days, seg_rows


def write_csv(path: pathlib.Path, fields: list[str], rows: list[dict]) -> None:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read_csv(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        return []
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def main() -> None:
    trains, days, segments = build()
    write_csv(TRAINS_FILE, TRAIN_FIELDS, trains)
    write_csv(DAYS_FILE, DAY_FIELDS, days)
    write_csv(SEGMENTS_FILE, SEGMENT_FIELDS, segments)
    n_complete = sum(d["complete"] for d in days)
    print(f"{len(json.loads(ANOMALIES_FILE.read_text(encoding='utf-8')))} abnormal days detected → {ANOMALIES_FILE}")
    print(
        f"Wrote {TRAINS_FILE} ({len(trains)} trains), {DAYS_FILE} "
        f"({len(days)} days, {n_complete} complete), {SEGMENTS_FILE} ({len(segments)} rows)"
    )


if __name__ == "__main__":
    main()
