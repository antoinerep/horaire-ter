"""Compute a daily summary of Lyon ↔ Le Puy delays and write STATS.md.

Reads gzipped JSONL files in data/, filters to the last 24h, restricted to
REGIONAURA TER trains (excludes TGV INOUI and Intercités passing through).

Output: STATS.md (overwritten on each run).
"""

from __future__ import annotations

import gzip
import json
import pathlib
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Callable
from zoneinfo import ZoneInfo

DATA_DIR = pathlib.Path("data")
OUT_FILE = pathlib.Path("STATS.md")
DETAIL_FILE = pathlib.Path("DETAIL.md")

# Europe/Paris handles CEST/CET DST automatically (stdlib zoneinfo, Python 3.9+).
PARIS_TZ = ZoneInfo("Europe/Paris")

# French national holidays 2025-2027. Add new years as needed. Regional Alsace-
# Moselle holidays (26 Dec, Vendredi saint) are excluded — the axis is outside.
FR_HOLIDAYS: frozenset[str] = frozenset({
    "2025-01-01", "2025-04-21", "2025-05-01", "2025-05-08",
    "2025-05-29", "2025-06-09", "2025-07-14", "2025-08-15",
    "2025-11-01", "2025-11-11", "2025-12-25",
    "2026-01-01", "2026-04-06", "2026-05-01", "2026-05-08",
    "2026-05-14", "2026-05-25", "2026-07-14", "2026-08-15",
    "2026-11-01", "2026-11-11", "2026-12-25",
    "2027-01-01", "2027-03-29", "2027-05-01", "2027-05-08",
    "2027-05-06", "2027-05-17", "2027-07-14", "2027-08-15",
    "2027-11-01", "2027-11-11", "2027-12-25",
})


def day_type(date_iso: str) -> str:
    """'férié' | 'weekend' | 'semaine'. date_iso is YYYY-MM-DD."""
    if date_iso in FR_HOLIDAYS:
        return "férié"
    weekday = datetime.fromisoformat(date_iso).weekday()
    return "weekend" if weekday >= 5 else "semaine"


# External events that skewed the daily numbers, added by hand as the incident
# is identified from press / weather bulletins. Keeps the day-by-day table
# honest — otherwise a canicule day looks like a systemic problem on the axis.
DAY_NOTES: dict[str, tuple[str, str]] = {
    "2026-07-08": (
        "canicule",
        "Vague de chaleur, 40 °C vallée du Rhône. SNCF a réduit son plan "
        "de transport aux heures chaudes (14 h-19 h). Alerte orange sur "
        "67 départements le 9/07.",
    ),
    "2026-07-09": (
        "canicule",
        "Suite de la canicule, alerte orange nationale, plusieurs "
        "départements du Sud-Est en alerte rouge.",
    ),
    "2026-07-17": (
        "orages",
        "Orages violents en AURA : interruptions Lyon-Bourg-en-Bresse "
        "(Villars-les-Dombes), Lyon-Roanne (Régny), Lyon-Annecy.",
    ),
}

# Old (pre-2026-11-24) stop_area ids → NeTEx ids, so history and new data
# share one referential. Matched by stop name on 2026-11-29.
LEGACY_STOP_IDS: dict[str, str] = {
    "stop_area:SNCF:87723197": "stop_area:SNC:FR::LMU:6af3bc70-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87722025": "stop_area:SNC:FR::LMU:8d3fa4b0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87722207": "stop_area:SNC:FR::LMO:6ac7a360-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87723502": "stop_area:SNC:FR::LMO:8d76e150-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87723528": "stop_area:SNC:FR::LMO:8d7337d0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87723536": "stop_area:SNC:FR::LMU:6dd02870-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87723544": "stop_area:SNC:FR::LMO:6dc9e6e0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87723569": "stop_area:SNC:FR::LMU:6ab8af40-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87723577": "stop_area:SNC:FR::LMU:6d9baaf0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87723585": "stop_area:SNC:FR::LMU:6d9876a0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87743716": "stop_area:SNC:FR::LMU:6890ed40-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87722405": "stop_area:SNC:FR::LMU:8d325e40-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726331": "stop_area:SNC:FR::LMU:6909edd0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726307": "stop_area:SNC:FR::LMU:87ac5610-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726000": "stop_area:SNC:FR::LMU:87ba38c0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87698662": "stop_area:SNC:FR::LMO:bfaabf70-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726190": "stop_area:SNC:FR::LMO:6b3d2180-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726174": "stop_area:SNC:FR::LMO:87b49370-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726901": "stop_area:SNC:FR::LMO:878ac450-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726703": "stop_area:SNC:FR::LMO:69016250-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726711": "stop_area:SNC:FR::LMO:6b28fd40-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726729": "stop_area:SNC:FR::LMU:87a35560-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726737": "stop_area:SNC:FR::LMO:87a63b90-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726760": "stop_area:SNC:FR::LMU:6b261710-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726778": "stop_area:SNC:FR::LMU:87a04820-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726794": "stop_area:SNC:FR::LMO:87972060-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87726786": "stop_area:SNC:FR::LMO:879d8900-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87734723": "stop_area:SNC:FR::LMU:6a49c0d0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87734731": "stop_area:SNC:FR::LMO:67d146c0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87734707": "stop_area:SNC:FR::LMU:85cb6110-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87734749": "stop_area:SNC:FR::LMU:85c51f80-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87734715": "stop_area:SNC:FR::LMU:85c82cc0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87734699": "stop_area:SNC:FR::LMU:85d217d0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87024380": "stop_area:SNC:FR::LMO:a3312aa0-cb0a-11e8-8bfa-f784c1c7c611:",
    "stop_area:SNCF:87589598": "stop_area:SNC:FR::LMO:8e9c4e80-cb0a-11e8-8bfa-f784c1c7c611:",
}

STE_HUB = "stop_area:SNC:FR::LMU:87ba38c0-cb0a-11e8-8bfa-f784c1c7c611:"  # Saint-Étienne Châteaucreux (trains)
LE_PUY = "stop_area:SNC:FR::LMU:85d217d0-cb0a-11e8-8bfa-f784c1c7c611:"
LYON_STOPS = {
    "stop_area:SNC:FR::LMU:6af3bc70-cb0a-11e8-8bfa-f784c1c7c611:",  # Lyon Part-Dieu
    "stop_area:SNC:FR::LMU:8d3fa4b0-cb0a-11e8-8bfa-f784c1c7c611:",  # Lyon Perrache
}

# Hub groups for axis filtering: a train is "on axis" if its journey covers
# at least 2 of these hub groups.
AXIS_HUBS = (
    LYON_STOPS,             # any Lyon hub
    {STE_HUB},              # Saint-Étienne Châteaucreux
    {LE_PUY},               # Le Puy-en-Velay terminus
)

# Stops exclusive to line C18 (Lyon ↔ Saint-Étienne). Trains touching any of
# these are on the Lyon-side segment; some also run to/from Ambérieu via Lyon.
C18_EXCLUSIVE_STOPS = frozenset({
    "stop_area:SNC:FR::LMU:6890ed40-cb0a-11e8-8bfa-f784c1c7c611:",  # Ambérieu-en-Bugey
    "stop_area:SNC:FR::LMO:6dc9e6e0-cb0a-11e8-8bfa-f784c1c7c611:",  # Beynost
    "stop_area:SNC:FR::LMO:8d76e150-cb0a-11e8-8bfa-f784c1c7c611:",  # Crépieux la Pape
    "stop_area:SNC:FR::LMU:6d9baaf0-cb0a-11e8-8bfa-f784c1c7c611:",  # La Valbonne
    "stop_area:SNC:FR::LMU:6af3bc70-cb0a-11e8-8bfa-f784c1c7c611:",  # Lyon Part Dieu
    "stop_area:SNC:FR::LMU:8d3fa4b0-cb0a-11e8-8bfa-f784c1c7c611:",  # Lyon Perrache
    "stop_area:SNC:FR::LMU:6d9876a0-cb0a-11e8-8bfa-f784c1c7c611:",  # Meximieux - Pérouges
    "stop_area:SNC:FR::LMO:8d7337d0-cb0a-11e8-8bfa-f784c1c7c611:",  # Miribel
    "stop_area:SNC:FR::LMU:6ab8af40-cb0a-11e8-8bfa-f784c1c7c611:",  # Montluel
    "stop_area:SNC:FR::LMO:6ac7a360-cb0a-11e8-8bfa-f784c1c7c611:",  # Oullins
    "stop_area:SNC:FR::LMU:6dd02870-cb0a-11e8-8bfa-f784c1c7c611:",  # Saint-Maurice-de-Beynost
})

# Stops exclusive to line P28 (Saint-Étienne ↔ Le Puy).
P28_EXCLUSIVE_STOPS = frozenset({
    "stop_area:SNC:FR::LMU:6b261710-cb0a-11e8-8bfa-f784c1c7c611:",  # Aurec
    "stop_area:SNC:FR::LMU:87a04820-cb0a-11e8-8bfa-f784c1c7c611:",  # Bas - Monistrol
    "stop_area:SNC:FR::LMO:87972060-cb0a-11e8-8bfa-f784c1c7c611:",  # Beauzac
    "stop_area:SNC:FR::LMO:67d146c0-cb0a-11e8-8bfa-f784c1c7c611:",  # Chamalières-sur-Loire
    "stop_area:SNC:FR::LMU:87a35560-cb0a-11e8-8bfa-f784c1c7c611:",  # Firminy
    "stop_area:SNC:FR::LMO:87a63b90-cb0a-11e8-8bfa-f784c1c7c611:",  # Fraisses - Unieux
    "stop_area:SNC:FR::LMO:69016250-cb0a-11e8-8bfa-f784c1c7c611:",  # La Ricamarie
    "stop_area:SNC:FR::LMU:85cb6110-cb0a-11e8-8bfa-f784c1c7c611:",  # Lavoûte-sur-Loire
    "stop_area:SNC:FR::LMO:6b28fd40-cb0a-11e8-8bfa-f784c1c7c611:",  # Le Chambon-Feugerolles
    "stop_area:SNC:FR::LMU:85d217d0-cb0a-11e8-8bfa-f784c1c7c611:",  # Le Puy-en-Velay
    "stop_area:SNC:FR::LMO:a3312aa0-cb0a-11e8-8bfa-f784c1c7c611:",  # Le Puy-en-Velay Lafayette
    "stop_area:SNC:FR::LMO:8e9c4e80-cb0a-11e8-8bfa-f784c1c7c611:",  # Le Puy - Hôpital E.Roux
    "stop_area:SNC:FR::LMO:879d8900-cb0a-11e8-8bfa-f784c1c7c611:",  # Pont de Lignon
    "stop_area:SNC:FR::LMU:85c51f80-cb0a-11e8-8bfa-f784c1c7c611:",  # Retournac
    "stop_area:SNC:FR::LMU:85c82cc0-cb0a-11e8-8bfa-f784c1c7c611:",  # Saint-Vincent le Château
    "stop_area:SNC:FR::LMU:6a49c0d0-cb0a-11e8-8bfa-f784c1c7c611:",  # Vorey
    "stop_area:SNC:FR::LMO:6b3d2180-cb0a-11e8-8bfa-f784c1c7c611:",  # Saint-Étienne Bellevue (P28-side urban)
    "stop_area:SNC:FR::LMO:87b49370-cb0a-11e8-8bfa-f784c1c7c611:",  # Saint-Étienne Le Clapier (P28-side urban)
    "stop_area:SNC:FR::LMO:878ac450-cb0a-11e8-8bfa-f784c1c7c611:",  # Saint-Étienne Carnot (P28-side urban)
})


def train_line(stops: list[dict]) -> str:
    """C18 if the journey visits any C18-exclusive stop, P28 for P28-exclusive,
    "C18+P28" for a through-service touching both sides, "?" if neither."""
    stop_ids = {s["stop_id"] for s in stops}
    on_c18 = bool(stop_ids & C18_EXCLUSIVE_STOPS)
    on_p28 = bool(stop_ids & P28_EXCLUSIVE_STOPS)
    if on_c18 and on_p28:
        return "C18+P28"
    if on_c18:
        return "C18"
    if on_p28:
        return "P28"
    return "?"

WINDOW_HOURS = 24
DELAY_THRESHOLD_SEC = 300  # 5 min = SNCF "en retard" threshold
MIN_CONNECTION_GAP_MIN = 5  # Less than 5 min real gap = missed
# Sampling /journeys (transfer + waiting summed) on Saint-Étienne axis pairs:
# Lyon ↔ Le Puy 7-50 min, Lyon ↔ Firminy 10-50 min, Ambérieu ↔ Le Puy via
# Saint-Étienne up to ~80 min on low-frequency evening links. 75 min covers
# the long tail without dragging in the next-day "next train".
CONNECTION_WINDOW_MIN = 75

# "REGIONAURA" before the 2026-11-24 NeTEx switch, "TER" after.
RELEVANT_LINES = {"REGIONAURA", "TER"}


def parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def normalize_vj_id(vj_id: str) -> str:
    """Navitia re-issues a train under a ":RealTime:UUID"-suffixed vj_id each
    time its realtime state changes. Strip the suffix so every variant of the
    same physical train shares one canonical id. Handles both legacy ids
    and NeTEx ids (which collect.py suffixes with "@YYYY-MM-DD")."""
    return vj_id.split(":RealTime:")[0]


def normalize_row(row: dict) -> dict:
    """Bring a row to the current referential: canonical vj_id and, for data
    collected before 2026-11-24, the new NeTEx stop_area id."""
    row["vj_id"] = normalize_vj_id(row["vj_id"])
    row["stop_id"] = LEGACY_STOP_IDS.get(row["stop_id"], row["stop_id"])
    return row


def load_rows(window_hours: int) -> list[dict]:
    cutoff = datetime.now(PARIS_TZ).replace(tzinfo=None) - timedelta(hours=window_hours)
    rows: list[dict] = []
    for f in sorted(DATA_DIR.glob("*.jsonl.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                row = json.loads(line)
                dt = parse_dt(row.get("base_dt"))
                if dt and dt >= cutoff and row.get("line_name") in RELEVANT_LINES:
                    normalize_row(row)
                    rows.append(row)
    return rows


def is_on_axis(stops: list[dict]) -> bool:
    """A train is on the Lyon ↔ Le Puy axis if its journey crosses at least
    two of the hub groups (Lyon, Saint-Étienne, Le Puy)."""
    visited_groups = sum(
        1 for hub in AXIS_HUBS if any(s["stop_id"] in hub for s in stops)
    )
    return visited_groups >= 2


def _row_quality(r: dict) -> tuple:
    """Realtime > base_schedule > cancelled. Within the same tier, the most
    recent observation (run_ts) wins so we keep the freshest delay value."""
    if r.get("cancelled"):
        return (0, r.get("run_ts", ""))
    if r.get("freshness") == "realtime":
        return (2, r.get("run_ts", ""))
    return (1, r.get("run_ts", ""))


def build_journeys(rows: list[dict]) -> dict[str, list[dict]]:
    """Group rows by canonical vj_id, keeping only the best-quality row per
    (stop, kind, base_dt) so the same train doesn't appear multiple times when
    Navitia issued several realtime variants."""
    by_vj: dict[str, dict[tuple, dict]] = defaultdict(dict)
    for r in rows:
        ev_key = (r["stop_id"], r["kind"], r["base_dt"])
        prev = by_vj[r["vj_id"]].get(ev_key)
        if prev is None or _row_quality(r) > _row_quality(prev):
            by_vj[r["vj_id"]][ev_key] = r
    out: dict[str, list[dict]] = {}
    for vj, events in by_vj.items():
        stops = list(events.values())
        stops.sort(key=lambda x: x["base_dt"])
        out[vj] = stops
    return out


def find_stop(stops: list[dict], stop_id: str, kind: str) -> dict | None:
    for s in stops:
        if s["stop_id"] == stop_id and s["kind"] == kind:
            return s
    return None


def best_event(stops: list[dict], stop_id: str, preferred_kind: str) -> dict | None:
    """Return the event at stop_id matching preferred_kind, falling back to
    any kind at the same stop. Recovers terminus events that were emitted
    under the opposite kind label by older collect.py runs."""
    primary = find_stop(stops, stop_id, preferred_kind)
    if primary:
        return primary
    return next((s for s in stops if s["stop_id"] == stop_id), None)


def visits(stops: list[dict], stop_id: str) -> dict | None:
    """First event observed at a given stop, regardless of kind. Robust to
    the terminus quirk where arrival/departure share a single timestamp."""
    return next((s for s in stops if s["stop_id"] == stop_id), None)


def visits_group(stops: list[dict], group: set[str]) -> dict | None:
    return next((s for s in stops if s["stop_id"] in group), None)


def from_lyon_to_ste(stops: list[dict]) -> bool:
    ste = visits(stops, STE_HUB)
    lyon = visits_group(stops, LYON_STOPS)
    return bool(ste and lyon and lyon["base_dt"] < ste["base_dt"])


def from_ste_to_lepuy(stops: list[dict]) -> bool:
    ste = visits(stops, STE_HUB)
    le_puy = visits(stops, LE_PUY)
    return bool(ste and le_puy and ste["base_dt"] < le_puy["base_dt"])


def from_lepuy_to_ste(stops: list[dict]) -> bool:
    ste = visits(stops, STE_HUB)
    le_puy = visits(stops, LE_PUY)
    return bool(ste and le_puy and le_puy["base_dt"] < ste["base_dt"])


def from_ste_to_lyon(stops: list[dict]) -> bool:
    ste = visits(stops, STE_HUB)
    lyon = visits_group(stops, LYON_STOPS)
    return bool(ste and lyon and ste["base_dt"] < lyon["base_dt"])


def max_arrival_delay(stops: list[dict]) -> int | None:
    delays = [s["delay_sec"] for s in stops if s["kind"] == "arr" and s.get("delay_sec") is not None]
    return max(delays) if delays else None


def origin_stop(stops: list[dict]) -> dict | None:
    """First observed departure on the axis (may not be the train's true origin
    if the train started outside our axis stops)."""
    deps = [s for s in stops if s["kind"] == "dep"]
    if deps:
        return deps[0]
    return stops[0] if stops else None


def origin_scheduled_dt(stops: list[dict]) -> datetime | None:
    o = origin_stop(stops)
    return parse_dt(o["base_dt"]) if o else None


def origin_stop_name(stops: list[dict]) -> str:
    o = origin_stop(stops)
    return o.get("stop_name", "?") if o else "?"


def hub_delay_sec(stops: list[dict]) -> int | None:
    """Worst delay observed at Saint-Étienne Châteaucreux for this train."""
    hub = [
        s["delay_sec"]
        for s in stops
        if s["stop_id"] == STE_HUB and s.get("delay_sec") is not None
    ]
    return max(hub) if hub else None


def is_origin_cancelled(stops: list[dict]) -> bool:
    o = origin_stop(stops)
    if not o or not o.get("cancelled"):
        return False
    # Ignore ADDITIONAL_SERVICE false positives: those are added trains that
    # appear in base_schedule but were never actually meant to run under this
    # vj_id — the /disruptions endpoint tags them explicitly.
    for s in stops:
        if s.get("disruption_effect") == "ADDITIONAL_SERVICE":
            return False
    return True


def direction_label(stops: list[dict]) -> str:
    return (stops[-1].get("direction") or "").strip()


def substitute_delay_sec(stops: list[dict], all_journeys: dict[str, list[dict]]) -> int | None:
    """For a cancelled train, find the next non-cancelled train departing the
    same stop in the same direction. Return wait time (realtime of next train
    minus scheduled time of cancelled train), in seconds."""
    o = origin_stop(stops)
    if not o:
        return None
    cancelled_base = parse_dt(o["base_dt"])
    direction = direction_label(stops)
    if not cancelled_base or not direction:
        return None
    candidates: list[tuple[datetime, datetime]] = []
    for vj, ss in all_journeys.items():
        if direction_label(ss) != direction:
            continue
        ev = next(
            (s for s in ss if s["stop_id"] == o["stop_id"] and s["kind"] == o["kind"]),
            None,
        )
        if not ev or ev.get("cancelled"):
            continue
        ev_base = parse_dt(ev["base_dt"])
        if not ev_base or ev_base <= cancelled_base:
            continue
        ev_real = parse_dt(ev.get("realtime_dt")) or ev_base
        candidates.append((ev_base, ev_real))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0])
    _, next_real = candidates[0]
    return int((next_real - cancelled_base).total_seconds())


def find_all_connections_at_ste(
    journeys: dict[str, list[dict]],
    window_min: int = CONNECTION_WINDOW_MIN,
) -> list[dict]:
    """For every train arriving at Saint-Étienne, list its candidate
    correspondences (first outbound per unique destination terminus within
    `window_min` minutes of scheduled arrival). Returns one row per
    (inbound, outbound destination)."""

    # Build sorted outbound candidates with their destinations.
    outbounds: list[dict] = []
    for vj, stops in journeys.items():
        d = best_event(stops, STE_HUB, "dep")
        if not d or d.get("cancelled"):
            continue
        terminus = (stops[-1].get("direction") or stops[-1].get("stop_name") or "?").strip()
        # Skip trains that terminate at Saint-Étienne (they don't go anywhere
        # else, so a transfer makes no sense).
        if stops[-1]["stop_id"] == STE_HUB:
            continue
        outbounds.append({"vj_id": vj, "stops": stops, "stop": d, "terminus": terminus})
    outbounds.sort(key=lambda x: x["stop"]["base_dt"])

    results: list[dict] = []
    for vj, stops in journeys.items():
        a = best_event(stops, STE_HUB, "arr")
        if not a or a.get("cancelled"):
            continue
        # Skip trains that originate at Saint-Étienne (no real "arrival").
        if stops[0]["stop_id"] == STE_HUB:
            continue
        a_base = parse_dt(a["base_dt"])
        a_real = parse_dt(a.get("realtime_dt")) or a_base
        inbound_terminus = (stops[-1].get("direction") or "").strip()
        inbound_origin_id = stops[0]["stop_id"]
        inbound_in_lyon = inbound_origin_id in LYON_STOPS

        seen_destinations: set[str] = set()
        for d_entry in outbounds:
            if d_entry["vj_id"] == vj:
                continue  # same train, not a transfer
            d_base = parse_dt(d_entry["stop"]["base_dt"])
            if d_base <= a_base:
                continue
            gap_min = (d_base - a_base).total_seconds() / 60
            if gap_min > window_min:
                break  # outbounds are sorted by base_dt — anything further is out of range
            term = d_entry["terminus"]
            outbound_dest_id = d_entry["stops"][-1]["stop_id"]
            if term in seen_destinations:
                continue  # already recorded the first outbound to this destination
            if term == inbound_terminus:
                continue  # inbound already goes there, transfer adds nothing
            # Skip round-trips: transferring back to where the inbound came from
            # makes no sense as a real connection.
            if outbound_dest_id == inbound_origin_id:
                continue
            if inbound_in_lyon and outbound_dest_id in LYON_STOPS:
                continue  # Lyon Part-Dieu ↔ Lyon Perrache via St-Étienne is silly
            seen_destinations.add(term)
            d_real = parse_dt(d_entry["stop"].get("realtime_dt")) or d_base
            realtime_gap = (d_real - a_real).total_seconds() / 60
            missed = realtime_gap < MIN_CONNECTION_GAP_MIN

            entry = {
                "inbound_vj": vj,
                "inbound_stops": stops,
                "arr_base": a_base,
                "arr_real": a_real,
                "arr_delay_sec": a.get("delay_sec") or 0,
                "intended_vj": d_entry["vj_id"],
                "intended_stops": d_entry["stops"],
                "intended_dep_base": d_base,
                "intended_dep_real": d_real,
                "intended_terminus": term,
                "scheduled_gap_min": gap_min,
                "realtime_gap_min": realtime_gap,
                "missed": missed,
            }
            if missed:
                # Next non-cancelled outbound to the same terminus, regardless
                # of how far in the future (capped at 3h to stay sane).
                for nx in outbounds:
                    if nx["vj_id"] == d_entry["vj_id"]:
                        continue
                    if nx["terminus"] != term:
                        continue
                    nx_base = parse_dt(nx["stop"]["base_dt"])
                    if nx_base <= d_base:
                        continue
                    if (nx_base - d_base).total_seconds() > 3 * 3600:
                        break
                    nx_real = parse_dt(nx["stop"].get("realtime_dt")) or nx_base
                    entry["next_vj"] = nx["vj_id"]
                    entry["next_stops"] = nx["stops"]
                    entry["next_dep_real"] = nx_real
                    entry["added_delay_sec"] = int((nx_real - d_base).total_seconds())
                    break
            results.append(entry)
    return results


def find_connections(
    journeys: dict[str, list[dict]],
    inbound_filter: Callable[[list[dict]], bool],
    outbound_filter: Callable[[list[dict]], bool],
) -> list[dict]:
    """For each inbound arrival at St-Étienne, identify the next outbound
    departure and compute whether the connection was missed."""
    outbound: list[dict] = []
    for vj, stops in journeys.items():
        if outbound_filter(stops):
            d = best_event(stops, STE_HUB, "dep")
            if d and not d.get("cancelled"):
                outbound.append({"vj_id": vj, "stop": d, "stops": stops})
    outbound.sort(key=lambda x: x["stop"]["base_dt"])

    results: list[dict] = []
    for vj, stops in journeys.items():
        if not inbound_filter(stops):
            continue
        a = best_event(stops, STE_HUB, "arr")
        if not a or a.get("cancelled"):
            continue
        a_base = parse_dt(a["base_dt"])
        a_real = parse_dt(a.get("realtime_dt")) or a_base

        candidates = [
            d for d in outbound
            if parse_dt(d["stop"]["base_dt"]) and parse_dt(d["stop"]["base_dt"]) > a_base
            and (parse_dt(d["stop"]["base_dt"]) - a_base) <= timedelta(minutes=CONNECTION_WINDOW_MIN)
        ]
        if not candidates:
            continue
        intended = candidates[0]
        i_base = parse_dt(intended["stop"]["base_dt"])
        i_real = parse_dt(intended["stop"].get("realtime_dt")) or i_base

        gap_min = (i_real - a_real).total_seconds() / 60
        missed = gap_min < MIN_CONNECTION_GAP_MIN

        result = {
            "inbound_vj": vj,
            "inbound_stops": stops,
            "arr_base": a_base,
            "arr_real": a_real,
            "arr_delay_sec": a["delay_sec"],
            "intended_vj": intended["vj_id"],
            "intended_stops": intended["stops"],
            "intended_dep_base": i_base,
            "intended_dep_real": i_real,
            "missed": missed,
            "gap_min": gap_min,
        }
        if missed:
            idx = outbound.index(intended)
            next_dep = outbound[idx + 1] if idx + 1 < len(outbound) else None
            if next_dep:
                n_real = parse_dt(next_dep["stop"].get("realtime_dt")) or parse_dt(next_dep["stop"]["base_dt"])
                result["next_vj"] = next_dep["vj_id"]
                result["next_stops"] = next_dep["stops"]
                result["next_dep_real"] = n_real
                result["added_delay_sec"] = int((n_real - i_base).total_seconds())
        results.append(result)
    return results


def fmt_table(headers: list[str], rows: list[list[str]]) -> str:
    if not rows:
        return ""
    out = ["| " + " | ".join(headers) + " |"]
    out.append("|" + "|".join(["---"] * len(headers)) + "|")
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def arrival_at(stops: list[dict], stop_id: str) -> tuple[datetime, datetime] | None:
    """Find the train's arrival at a given stop. Returns (scheduled, realtime),
    or None if the stop isn't on the train's journey."""
    for s in stops:
        if s["stop_id"] == stop_id:
            base = parse_dt(s["base_dt"])
            real = parse_dt(s.get("realtime_dt")) or base
            if base and real:
                return base, real
    return None


def daily_lyon_lepuy_summary() -> list[dict]:
    """One row per data day. Reads every data/<date>.jsonl.gz, builds
    journeys for that day, and computes Lyon ↔ Le Puy aggregates (both
    directions merged)."""
    summaries: list[dict] = []
    for f in sorted(DATA_DIR.glob("*.jsonl.gz")):
        # Filename is YYYY-MM-DD.jsonl.gz; .stem strips the .gz, so .stem.replace strips .jsonl too.
        date_str = f.stem.replace(".jsonl", "")
        rows: list[dict] = []
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                row = json.loads(line)
                if row.get("line_name") not in RELEVANT_LINES:
                    continue
                normalize_row(row)
                rows.append(row)
        if not rows:
            continue
        journeys = build_journeys(rows)
        journeys = {v: s for v, s in journeys.items() if is_on_axis(s)}
        all_conn = find_all_connections_at_ste(journeys)
        ll = lyon_lepuy_journeys(all_conn)
        if not ll:
            continue
        delays_sec = sorted(j["total_delay_sec"] for j in ll)
        summaries.append({
            "date": date_str,
            "n": len(ll),
            "missed": sum(1 for j in ll if j["missed"]),
            "p50_min": percentile(delays_sec, 50) / 60,
            "p80_min": percentile(delays_sec, 80) / 60,
            "p90_min": percentile(delays_sec, 90) / 60,
            "p95_min": percentile(delays_sec, 95) / 60,
            "p99_min": percentile(delays_sec, 99) / 60,
        })
    return summaries


def lyon_lepuy_journeys(
    connections: list[dict],
) -> list[dict]:
    """Filter Saint-Étienne connections to the Lyon ↔ Le Puy axis, then
    compute the user's experienced delay at the FINAL destination (Le Puy or
    Lyon), accounting for missed correspondences by following through to the
    next train actually taken."""
    out: list[dict] = []
    for c in connections:
        inbound_origin_id = c["inbound_stops"][0]["stop_id"]
        outbound_dest_id = c["intended_stops"][-1]["stop_id"]
        if inbound_origin_id in LYON_STOPS and outbound_dest_id == LE_PUY:
            direction = "Lyon → Le Puy"
        elif inbound_origin_id == LE_PUY and outbound_dest_id in LYON_STOPS:
            direction = "Le Puy → Lyon"
        else:
            continue

        if c["missed"]:
            taken = c.get("next_stops")
            if taken is None:
                continue  # fallback not found, can't compute total delay
        else:
            taken = c["intended_stops"]

        intended_arr = arrival_at(c["intended_stops"], outbound_dest_id)
        taken_arr = arrival_at(taken, outbound_dest_id)
        if intended_arr is None or taken_arr is None:
            continue

        scheduled_arr_at_dest = intended_arr[0]  # what user expected at destination
        actual_arr_at_dest = taken_arr[1]        # what the user actually got
        total_delay_sec = int((actual_arr_at_dest - scheduled_arr_at_dest).total_seconds())
        out.append({
            "direction": direction,
            "missed": c["missed"],
            "total_delay_sec": max(0, total_delay_sec),
            "arr_base": c["arr_base"],
            "inbound_train": train_label(c["inbound_stops"]),
            "intended_leg2": train_label(c["intended_stops"]),
            "taken_leg2": train_label(taken),
        })
    return out


def mermaid_line_chart(title: str, x_labels: list[str], values: list[float]) -> list[str]:
    """Render a Mermaid xychart-beta line chart. GitHub renders this natively."""
    y_max = max(10, max(values) * 1.2) if values else 10
    x_axis = "[" + ", ".join(f'"{d}"' for d in x_labels) + "]"
    return [
        "```mermaid",
        "xychart-beta",
        f'    title "{title}"',
        f"    x-axis {x_axis}",
        f'    y-axis "Retard (min)" 0 --> {y_max:.0f}',
        "    line [" + ", ".join(f"{v:.1f}" for v in values) + "]",
        "```",
    ]


def daily_general_summary() -> list[dict]:
    """One row per data day. All REGIONAURA TER axis trains' arrival delay
    distribution (includes substitute delay for cancellations)."""
    summaries: list[dict] = []
    for f in sorted(DATA_DIR.glob("*.jsonl.gz")):
        date_str = f.stem.replace(".jsonl", "")
        rows: list[dict] = []
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                row = json.loads(line)
                if row.get("line_name") not in RELEVANT_LINES:
                    continue
                normalize_row(row)
                rows.append(row)
        if not rows:
            continue
        journeys = build_journeys(rows)
        journeys = {v: s for v, s in journeys.items() if is_on_axis(s)}
        cancelled_local: dict[str, int | None] = {}
        for vj, stops in journeys.items():
            if is_origin_cancelled(stops):
                cancelled_local[vj] = substitute_delay_sec(stops, journeys)
        delays: list[int] = []
        for vj, stops in journeys.items():
            if vj in cancelled_local:
                continue
            d = max_arrival_delay(stops)
            if d is not None:
                delays.append(d)
        for d in cancelled_local.values():
            if d is not None:
                delays.append(d)
        if not delays:
            continue
        delays_sec = sorted(delays)
        n_over_5 = sum(1 for d in delays_sec if d > 300)
        summaries.append({
            "date": date_str,
            "type": day_type(date_str),
            "n": len(delays_sec),
            "cancelled": len(cancelled_local),
            "pct_over_5": n_over_5 / len(delays_sec) * 100,
            "p50_min": percentile(delays_sec, 50) / 60,
            "p80_min": percentile(delays_sec, 80) / 60,
            "p90_min": percentile(delays_sec, 90) / 60,
            "p95_min": percentile(delays_sec, 95) / 60,
            "p99_min": percentile(delays_sec, 99) / 60,
            "delays_sec": delays_sec,  # kept for by-day-type aggregation
        })
    return summaries


def percentile(values: list[float], p: float) -> float:
    """Linear-interpolation percentile (matches numpy default)."""
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * (p / 100.0)
    f = int(k)
    if f >= len(s) - 1:
        return float(s[-1])
    return s[f] + (s[f + 1] - s[f]) * (k - f)


def train_label(stops: list[dict]) -> str:
    return stops[-1].get("train_name") or stops[-1].get("vj_id", "?")


def train_reason(stops: list[dict]) -> tuple[str, str]:
    """Return (effect, reason) attached to the train's disruption, if any.
    All rows for the same vj_id share the same reason once collect.py has
    enriched them, so we just grab the first non-empty pair."""
    for s in stops:
        r = s.get("disruption_reason")
        if r:
            return (s.get("disruption_effect") or "", r)
    return ("", "")


def format_dest(s: str) -> str:
    """Annotate Ambérieu destinations with the via-Lyon Part-Dieu routing so
    readers know the train doesn't go there directly from Saint-Étienne."""
    if "ambérieu" in s.lower():
        base = s.split(" (")[0]
        return f"{base} (via Lyon Part-Dieu)"
    return s


def write_no_data() -> None:
    now = datetime.now(timezone.utc)
    OUT_FILE.write_text(
        f"# Statistiques TER Lyon ↔ Le Puy\n\n"
        f"_Mis à jour le {now:%Y-%m-%d %H:%M UTC} — pas de donnée disponible sur "
        f"la fenêtre des dernières {WINDOW_HOURS} heures._\n"
    )


def main() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    rows = load_rows(WINDOW_HOURS)
    if not rows:
        write_no_data()
        print(f"Wrote {OUT_FILE} (no data)")
        return

    journeys = build_journeys(rows)
    # Restrict to trains that actually run on the Lyon ↔ Le Puy axis.
    journeys = {vj: stops for vj, stops in journeys.items() if is_on_axis(stops)}

    # Cancelled trains: substitute delay = wait for next same-direction train.
    cancelled: dict[str, int | None] = {}
    for vj, stops in journeys.items():
        if is_origin_cancelled(stops):
            cancelled[vj] = substitute_delay_sec(stops, journeys)

    # Delays from realtime observations (excludes cancelled trains).
    delays: dict[str, int] = {}
    for vj, stops in journeys.items():
        if vj in cancelled:
            continue
        d = max_arrival_delay(stops)
        if d is not None:
            delays[vj] = d

    total_observed = len(delays) + len(cancelled)
    delayed = {vj: d for vj, d in delays.items() if d >= DELAY_THRESHOLD_SEC}
    n_disrupted = len(delayed) + len(cancelled)
    pct_disrupted = (n_disrupted / total_observed * 100) if total_observed else 0.0
    # Median delay including cancellations: use substitute delay where known.
    all_delay_values = list(delays.values()) + [d for d in cancelled.values() if d is not None]
    med_delay_min = (median(all_delay_values) / 60) if all_delay_values else 0.0

    all_conn = find_all_connections_at_ste(journeys)
    missed = [c for c in all_conn if c["missed"]]

    # User-experienced wait at St-Étienne for each transfer attempt.
    experienced_waits: list[int] = []
    for c in all_conn:
        if c["missed"] and "next_dep_real" in c:
            wait = (c["next_dep_real"] - c["intended_dep_base"]).total_seconds()
        else:
            wait = (c["intended_dep_real"] - c["intended_dep_base"]).total_seconds()
        experienced_waits.append(int(max(0, wait)))
    med_exp_min = (median(experienced_waits) / 60) if experienced_waits else 0.0

    now = datetime.now(timezone.utc)
    lines: list[str] = []
    lines.append("# Statistiques TER Lyon ↔ Le Puy")
    lines.append("")
    lines.append(
        f"_Mis à jour le {now:%Y-%m-%d %H:%M UTC} — fenêtre des dernières "
        f"{WINDOW_HOURS} heures. Trains REGIONAURA uniquement._"
    )
    lines.append("")
    lines.append("## Vue d'ensemble")
    lines.append("")
    lines.append(f"- **Trains observés** : {total_observed}")
    lines.append(f"- **Trains annulés** : {len(cancelled)}")
    lines.append(
        f"- **Trains en retard ≥ 5 min ou annulés** : {n_disrupted} ({pct_disrupted:.1f} %)"
    )
    lines.append("")
    if all_conn:
        pct_missed = len(missed) / len(all_conn) * 100
        lines.append(
            f"- **Correspondances à St-Étienne Châteaucreux** : {len(all_conn)} analysées, "
            f"**{len(missed)} loupées** ({pct_missed:.1f} %). Médiane retard ressenti à "
            f"St-Étienne : {med_exp_min:.1f} min."
        )
        lines.append("")

    if all_delay_values:
        lines.append("## Distribution des retards à l'arrivée")
        lines.append("")
        lines.append(
            "**Périmètre :** TER REGIONAURA (Auvergne-Rhône-Alpes) sur l'axe "
            "Lyon ↔ Saint-Étienne ↔ Le Puy-en-Velay — trains qui passent par "
            "au moins 2 des 3 hubs (Lyon Part-Dieu/Perrache, Saint-Étienne "
            "Châteaucreux, Le Puy-en-Velay). Lignes C18 et P28 essentiellement. "
            "TGV, Intercités et trains hors-axe exclus. Annulations comptées "
            "au retard du prochain train de même direction. Hors correspondance "
            "(voir la section dédiée plus bas)."
        )
        lines.append("")
        n = len(all_delay_values)
        n_over_5 = sum(1 for d in all_delay_values if d > 300)
        pct_5 = n_over_5 / n * 100
        lines.append(
            f"**{pct_5:.1f} % des trains arrivent avec un retard supérieur à 5 min** "
            f"(fenêtre {WINDOW_HOURS} h glissante)."
        )
        lines.append("")
        pct_rows = []
        for p in (50, 80, 90, 95, 99):
            v_min = percentile(all_delay_values, p) / 60
            label = "à l'heure" if v_min < 0.5 else f"≤ {v_min:.0f} min"
            pct_rows.append([f"{p} %", label])
        lines.append(fmt_table(["Percentile", "Retard"], pct_rows))
        lines.append("")

        # Line split (C18 vs P28): show current-window trains per line.
        by_line: dict[str, list[int]] = defaultdict(list)
        by_line_cancelled: Counter[str] = Counter()
        for vj, stops in journeys.items():
            line = train_line(stops)
            if vj in cancelled:
                by_line_cancelled[line] += 1
                sub = cancelled[vj]
                if sub is not None:
                    by_line[line].append(sub)
            else:
                d = delays.get(vj)
                if d is not None:
                    by_line[line].append(d)
        if by_line:
            lines.append("### Par ligne (fenêtre 24 h)")
            lines.append("")
            line_rows = []
            for line_name in ("C18", "P28", "C18+P28", "?"):
                ds = by_line.get(line_name, [])
                if not ds:
                    continue
                n = len(ds)
                n_over_5 = sum(1 for d in ds if d > 300)
                p90 = percentile(ds, 90) / 60
                p99 = percentile(ds, 99) / 60
                label_line = {
                    "C18": "C18 — Lyon ↔ St-Étienne",
                    "P28": "P28 — St-Étienne ↔ Le Puy",
                    "C18+P28": "C18+P28 (through-service)",
                    "?": "Non classé",
                }[line_name]
                line_rows.append([
                    label_line,
                    str(n),
                    str(by_line_cancelled[line_name]),
                    f"{n_over_5 / n * 100:.1f} %",
                    "à l'heure" if p90 < 0.5 else f"{p90:.0f} min",
                    "à l'heure" if p99 < 0.5 else f"{p99:.0f} min",
                ])
            lines.append(fmt_table(
                ["Ligne", "Trains", "Annulés", "% > 5 min", "P90", "P99"],
                line_rows,
            ))
            lines.append("")

        daily_gen = daily_general_summary()
        if daily_gen:
            # Aggregate by day type across the full history.
            by_type: dict[str, list[int]] = defaultdict(list)
            by_type_n_days: Counter[str] = Counter()
            by_type_cancelled: Counter[str] = Counter()
            for d in daily_gen:
                t = d["type"]
                by_type[t].extend(d["delays_sec"])
                by_type_n_days[t] += 1
                by_type_cancelled[t] += d["cancelled"]
            if by_type:
                lines.append("### Par type de jour (tout l'historique)")
                lines.append("")
                type_rows = []
                for t in ("semaine", "weekend", "férié"):
                    ds = by_type.get(t, [])
                    if not ds:
                        continue
                    n = len(ds)
                    n_over_5 = sum(1 for d in ds if d > 300)
                    p90 = percentile(ds, 90) / 60
                    p99 = percentile(ds, 99) / 60
                    type_rows.append([
                        t.capitalize(),
                        str(by_type_n_days[t]),
                        str(n),
                        str(by_type_cancelled[t]),
                        f"{n_over_5 / n * 100:.1f} %",
                        "à l'heure" if p90 < 0.5 else f"{p90:.0f} min",
                        "à l'heure" if p99 < 0.5 else f"{p99:.0f} min",
                    ])
                lines.append(fmt_table(
                    ["Type", "Jours", "Trains", "Annulés", "% > 5 min", "P90", "P99"],
                    type_rows,
                ))
                lines.append("")

            dates_short = [d["date"][-5:] for d in daily_gen]
            lines.append("### P90 par jour _(le 10 % le plus en retard reste sous cette barre)_")
            lines.append("")
            lines.extend(mermaid_line_chart(
                "P90 retard à l'arrivée (min)",
                dates_short,
                [d["p90_min"] for d in daily_gen],
            ))
            lines.append("")
            lines.append("### P99 par jour _(le pire 1 %, dominé par les retards lourds et annulations)_")
            lines.append("")
            lines.extend(mermaid_line_chart(
                "P99 retard à l'arrivée (min)",
                dates_short,
                [d["p99_min"] for d in daily_gen],
            ))
            lines.append("")
            lines.append("### Percentiles par jour")
            lines.append("")

            def fmt_gen(v: float) -> str:
                return "à l'heure" if v < 0.5 else f"{v:.0f} min"

            gen_rows = []
            seen_notes: list[tuple[str, str, str]] = []  # (date, short, long)
            for d in daily_gen:
                note = DAY_NOTES.get(d["date"])
                short_note = note[0] if note else ""
                if note:
                    seen_notes.append((d["date"], note[0], note[1]))
                gen_rows.append([
                    d["date"],
                    d["type"],
                    str(d["n"]),
                    str(d["cancelled"]),
                    f"{d['pct_over_5']:.1f} %",
                    fmt_gen(d["p50_min"]),
                    fmt_gen(d["p80_min"]),
                    fmt_gen(d["p90_min"]),
                    fmt_gen(d["p95_min"]),
                    fmt_gen(d["p99_min"]),
                    short_note,
                ])
            lines.append(fmt_table(
                ["Jour", "Type", "Trains", "Annulés", "% > 5 min", "P50", "P80", "P90", "P95", "P99", "Note"],
                gen_rows,
            ))
            lines.append("")
            if seen_notes:
                lines.append("**Contexte des jours annotés :**")
                for date_iso, _short, long_txt in seen_notes:
                    lines.append(f"- **{date_iso}** — {long_txt}")
                lines.append("")

    # Motifs de retard: aggregate reasons across disrupted trains
    # (delayed ≥ 5 min or cancelled). One reason per train.
    reason_counter: Counter[tuple[str, str]] = Counter()
    for vj in list(delayed) + list(cancelled):
        effect, reason = train_reason(journeys[vj])
        if reason:
            reason_counter[(effect, reason)] += 1
    if reason_counter:
        lines.append("## Motifs de retard (fenêtre 24 h)")
        lines.append("")
        lines.append(
            "_Motifs remontés par l'API SNCF `/disruptions` pour les trains en retard "
            "≥ 5 min ou annulés sur la fenêtre. Un motif = un train._"
        )
        lines.append("")
        n_reasoned = sum(reason_counter.values())
        n_disrupted_total = len(delayed) + len(cancelled)
        lines.append(
            f"**{n_reasoned}/{n_disrupted_total}** trains perturbés associés à un motif."
        )
        lines.append("")
        motif_rows = []
        for (effect, reason), count in reason_counter.most_common(10):
            motif_rows.append([str(count), effect or "—", reason])
        lines.append(fmt_table(["Trains", "Effet", "Motif"], motif_rows))
        lines.append("")

    # Focus Lyon ↔ Le Puy: experienced delay at the FINAL destination,
    # including the effect of missed correspondences. Both directions merged.
    ll_journeys = lyon_lepuy_journeys(all_conn)
    if ll_journeys:
        lines.append("## Focus Lyon ↔ Le Puy (correspondance Saint-Étienne incluse)")
        lines.append("")
        n_ll = len(ll_journeys)
        n_ll_missed = sum(1 for j in ll_journeys if j["missed"])
        delays_sec = sorted(j["total_delay_sec"] for j in ll_journeys)
        n_over_5 = sum(1 for d in delays_sec if d > 300)
        pct_over_5 = n_over_5 / n_ll * 100
        lines.append(
            f"{n_ll} trajets analysés (les deux sens fusionnés), dont "
            f"{n_ll_missed} avec correspondance loupée. Le retard est mesuré à la "
            f"gare d'arrivée finale, en prenant le train de substitution si la "
            f"correspondance à Saint-Étienne a été ratée."
        )
        lines.append("")
        lines.append(
            f"**{pct_over_5:.1f} %** des trajets avec un retard d'arrivée > 5 min."
        )
        lines.append("")
        pct_rows = []
        for p in (50, 80, 90, 95, 99):
            v_min = percentile(delays_sec, p) / 60
            label = "à l'heure" if v_min < 0.5 else f"≤ {v_min:.0f} min"
            pct_rows.append([f"{p} %", label])
        lines.append(fmt_table(["Percentile", "Retard arrivée"], pct_rows))
        lines.append("")

    # Daily evolution: merge Lyon → Le Puy and Le Puy → Lyon directions.
    daily = daily_lyon_lepuy_summary()
    if daily:
        lines.append("## Évolution quotidienne Lyon ↔ Le Puy")
        lines.append("")
        lines.append(
            "Retard à l'arrivée par jour, les deux sens fusionnés. Le retard "
            "intègre l'effet d'une correspondance loupée à Saint-Étienne "
            "(= attente du prochain train pris)."
        )
        lines.append("")
        dates = [d["date"][-5:] for d in daily]
        lines.append("### P90 par jour _(le 10 % le plus en retard reste sous cette barre)_")
        lines.append("")
        lines.extend(mermaid_line_chart(
            "P90 retard Lyon ↔ Le Puy (min)", dates, [d["p90_min"] for d in daily]
        ))
        lines.append("")
        lines.append("### P99 par jour _(le pire 1 %, dominé par les correspondances loupées)_")
        lines.append("")
        lines.extend(mermaid_line_chart(
            "P99 retard Lyon ↔ Le Puy (min)", dates, [d["p99_min"] for d in daily]
        ))
        lines.append("")

        # Daily percentile table — full breakdown 50/80/90/95/99 per day.
        lines.append("### Percentiles par jour")
        lines.append("")
        def fmt(v: float) -> str:
            return "à l'heure" if v < 0.5 else f"{v:.0f} min"
        daily_rows = []
        for d in daily:
            daily_rows.append([
                d["date"],
                str(d["n"]),
                str(d["missed"]),
                fmt(d["p50_min"]),
                fmt(d["p80_min"]),
                fmt(d["p90_min"]),
                fmt(d["p95_min"]),
                fmt(d["p99_min"]),
            ])
        lines.append(fmt_table(
            ["Jour", "Trajets", "Loupées", "P50", "P80", "P90", "P95", "P99"],
            daily_rows,
        ))
        lines.append("")

    # Stats file gets a pointer to the detail file.
    lines.append(
        f"📄 **Listes détaillées** (trains en retard + correspondances) : "
        f"voir [DETAIL.md]({DETAIL_FILE.name})."
    )
    lines.append("")

    OUT_FILE.write_text("\n".join(lines))

    # DETAIL.md: lists pulled out of the stats dashboard.
    detail: list[str] = []
    detail.append("# Détails Lyon ↔ Le Puy")
    detail.append("")
    detail.append(
        f"_Mis à jour le {now:%Y-%m-%d %H:%M UTC} — fenêtre des dernières "
        f"{WINDOW_HOURS} heures. Trains REGIONAURA uniquement. "
        f"Vue d'ensemble : [STATS.md]({OUT_FILE.name})._"
    )
    detail.append("")

    disrupted: list[tuple[str, int, str]] = []
    for vj, d in delayed.items():
        disrupted.append((vj, d, "Retard"))
    for vj, d in cancelled.items():
        disrupted.append((vj, d if d is not None else -1, "ANNULÉ"))
    if disrupted:
        detail.append("## Trains en retard ou annulés")
        detail.append("")
        train_rows = []
        for vj, eff_delay, status in sorted(disrupted, key=lambda x: -x[1])[:50]:
            stops = journeys[vj]
            sched = origin_scheduled_dt(stops)
            hub = hub_delay_sec(stops)
            _, reason = train_reason(stops)
            if status == "ANNULÉ":
                delay_str = (
                    f"+{eff_delay // 60} min (train suivant)" if eff_delay >= 0 else "—"
                )
                hub_str = "—"
            else:
                delay_str = f"+{eff_delay // 60} min"
                hub_str = f"+{hub // 60} min" if hub is not None else "—"
            train_rows.append([
                train_label(stops),
                sched.strftime("%d/%m") if sched else "?",
                sched.strftime("%H:%M") if sched else "?",
                format_dest(origin_stop_name(stops)),
                format_dest((stops[-1].get("direction") or "?")[:50]),
                status,
                delay_str,
                hub_str,
                (reason or "—")[:80],
            ])
        detail.append(fmt_table(
            ["Train", "Jour", "Heure prévue", "Origine", "Destination", "Statut", "Retard ressenti", "Retard à St-Étienne", "Motif"],
            train_rows,
        ))
        detail.append("")

    if all_conn:
        detail.append("## Correspondances à St-Étienne Châteaucreux")
        detail.append("")
        detail.append(
            f"{len(all_conn)} correspondances analysées (toute destination), dont "
            f"**{len(missed)} loupées** (gap réel < {MIN_CONNECTION_GAP_MIN} min). "
            f"Fenêtre de candidat : {CONNECTION_WINDOW_MIN} min après l'arrivée prévue."
        )
        detail.append("")
        rows_out = []

        def conn_sort_key(c):
            if c["missed"] and "next_dep_real" in c:
                exp = c["added_delay_sec"]
            else:
                exp = int((c["intended_dep_real"] - c["intended_dep_base"]).total_seconds())
            return (-int(c["missed"]), -exp, c["scheduled_gap_min"])

        missed_sorted = [c for c in all_conn if c["missed"]]
        on_time_sorted = sorted(
            [c for c in all_conn if not c["missed"]],
            key=lambda c: c["scheduled_gap_min"],
        )[:50]
        for c in sorted(missed_sorted, key=conn_sort_key) + on_time_sorted:
            inbound_name = train_label(c["inbound_stops"])
            origin = format_dest(origin_stop_name(c["inbound_stops"]))
            day_str = c["arr_base"].strftime("%d/%m")
            arr_delay_sec = c.get("arr_delay_sec") or 0
            arr_str = c["arr_real"].strftime("%H:%M") + (
                f" (+{arr_delay_sec // 60}m)" if arr_delay_sec >= 60 else ""
            )
            sched_gap = f"{c['scheduled_gap_min']:.0f} min"
            if c["missed"]:
                if "next_dep_real" in c:
                    taken_stops = c["next_stops"]
                    taken_real = c["next_dep_real"]
                    exp_sec = c["added_delay_sec"]
                    status = "LOUPÉE"
                else:
                    taken_stops = None
                    taken_real = None
                    exp_sec = None
                    status = "LOUPÉE (hors fenêtre 3h)"
            else:
                taken_stops = c["intended_stops"]
                taken_real = c["intended_dep_real"]
                exp_sec = int((c["intended_dep_real"] - c["intended_dep_base"]).total_seconds())
                status = "à l'heure"
            if taken_stops is not None:
                taken_name = train_label(taken_stops)
                taken_str = f"{taken_name} {taken_real:%H:%M}"
            else:
                taken_name = "—"
                taken_str = "—"
            destination = format_dest(c["intended_terminus"][:50])
            exp_str = f"+{max(0, exp_sec) // 60} min" if exp_sec is not None else "—"
            rows_out.append([
                day_str,
                inbound_name,
                origin,
                arr_str,
                taken_str,
                destination,
                sched_gap,
                status,
                exp_str,
            ])
        detail.append(fmt_table(
            ["Jour", "Train arr.", "Origine", "Arr. St-Étienne", "Train pris", "Destination", "Écart prévu", "Statut", "Retard ressenti"],
            rows_out,
        ))
        detail.append("")

    DETAIL_FILE.write_text("\n".join(detail))

    print(
        f"Wrote {OUT_FILE} + {DETAIL_FILE} "
        f"({len(rows)} rows, {total_observed} trains, "
        f"{len(delayed)} delayed, {len(cancelled)} cancelled, "
        f"{len(missed)} missed connections)."
    )


if __name__ == "__main__":
    main()
