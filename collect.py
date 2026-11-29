"""Collect realtime departures + arrivals on the Lyon ↔ Saint-Étienne ↔ Le Puy
axes from the SNCF / Navitia API.

The SNCF realtime API only retains realtime data for a few hours, so this script
runs frequently (every 2h via GitHub Actions) and accumulates observations into
a daily file. Each row records `base_*` (scheduled) and `*_date_time` (realtime)
for both arrival and departure at one stop_area for one train.

Output: `data/YYYY-MM-DD.jsonl.gz`, one row per (train, stop, direction) event.
    {date, run_ts, vj_id, train_name, line_name, direction,
     stop_id, stop_name, kind (dep|arr), base_dt, realtime_dt,
     delay_sec, freshness, status}

Re-runs append + deduplicate on (vj_id, stop_id, kind, base_dt).

Usage:
    SNCF_API_KEY=xxx python collect.py             # default: capture past 4h
    SNCF_API_KEY=xxx python collect.py --backfill  # capture full current day
    SNCF_API_KEY=xxx python collect.py --refresh-stops  # regenerate STOPS list
"""

from __future__ import annotations

import gzip
import json
import os
import pathlib
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterator

import requests
from requests.auth import HTTPBasicAuth

API_BASE = "https://api.sncf.com/v1/coverage/sncf"

# Curated train stops on the Lyon ↔ Saint-Étienne ↔ Le Puy axes (C18 + P28).
# Bus stops, gares routières and TCL stops are excluded.
# Regenerate with `python collect.py --refresh-stops`.
STOPS: dict[str, str] = {
    "stop_area:SNC:FR::LMU:6af3bc70-cb0a-11e8-8bfa-f784c1c7c611:": "Lyon Part Dieu",
    "stop_area:SNC:FR::LMU:8d3fa4b0-cb0a-11e8-8bfa-f784c1c7c611:": "Lyon Perrache",
    "stop_area:SNC:FR::LMO:6ac7a360-cb0a-11e8-8bfa-f784c1c7c611:": "Oullins",
    "stop_area:SNC:FR::LMO:8d76e150-cb0a-11e8-8bfa-f784c1c7c611:": "Crépieux la Pape",
    "stop_area:SNC:FR::LMO:8d7337d0-cb0a-11e8-8bfa-f784c1c7c611:": "Miribel",
    "stop_area:SNC:FR::LMU:6dd02870-cb0a-11e8-8bfa-f784c1c7c611:": "Saint-Maurice-de-Beynost",
    "stop_area:SNC:FR::LMO:6dc9e6e0-cb0a-11e8-8bfa-f784c1c7c611:": "Beynost",
    "stop_area:SNC:FR::LMU:6ab8af40-cb0a-11e8-8bfa-f784c1c7c611:": "Montluel",
    "stop_area:SNC:FR::LMU:6d9baaf0-cb0a-11e8-8bfa-f784c1c7c611:": "La Valbonne",
    "stop_area:SNC:FR::LMU:6d9876a0-cb0a-11e8-8bfa-f784c1c7c611:": "Meximieux - Pérouges",
    "stop_area:SNC:FR::LMU:6890ed40-cb0a-11e8-8bfa-f784c1c7c611:": "Ambérieu-en-Bugey",
    "stop_area:SNC:FR::LMU:8d325e40-cb0a-11e8-8bfa-f784c1c7c611:": "Givors Ville",
    "stop_area:SNC:FR::LMU:6909edd0-cb0a-11e8-8bfa-f784c1c7c611:": "Rive-de-Gier",
    "stop_area:SNC:FR::LMU:87ac5610-cb0a-11e8-8bfa-f784c1c7c611:": "Saint-Chamond",
    "stop_area:SNC:FR::LMU:87ba38c0-cb0a-11e8-8bfa-f784c1c7c611:": "Saint-Étienne Châteaucreux",
    "stop_area:SNC:FR::LMO:bfaabf70-cb0a-11e8-8bfa-f784c1c7c611:": "Saint-Étienne Châteaucreux Gare Routière",
    "stop_area:SNC:FR::LMO:6b3d2180-cb0a-11e8-8bfa-f784c1c7c611:": "Saint-Étienne Bellevue",
    "stop_area:SNC:FR::LMO:87b49370-cb0a-11e8-8bfa-f784c1c7c611:": "Saint-Étienne Le Clapier",
    "stop_area:SNC:FR::LMO:878ac450-cb0a-11e8-8bfa-f784c1c7c611:": "Saint-Étienne Carnot",
    "stop_area:SNC:FR::LMO:69016250-cb0a-11e8-8bfa-f784c1c7c611:": "La Ricamarie",
    "stop_area:SNC:FR::LMO:6b28fd40-cb0a-11e8-8bfa-f784c1c7c611:": "Le Chambon-Feugerolles",
    "stop_area:SNC:FR::LMU:87a35560-cb0a-11e8-8bfa-f784c1c7c611:": "Firminy",
    "stop_area:SNC:FR::LMO:87a63b90-cb0a-11e8-8bfa-f784c1c7c611:": "Fraisses - Unieux",
    "stop_area:SNC:FR::LMU:6b261710-cb0a-11e8-8bfa-f784c1c7c611:": "Aurec",
    "stop_area:SNC:FR::LMU:87a04820-cb0a-11e8-8bfa-f784c1c7c611:": "Bas - Monistrol",
    "stop_area:SNC:FR::LMO:87972060-cb0a-11e8-8bfa-f784c1c7c611:": "Beauzac",
    "stop_area:SNC:FR::LMO:879d8900-cb0a-11e8-8bfa-f784c1c7c611:": "Pont de Lignon",
    "stop_area:SNC:FR::LMU:6a49c0d0-cb0a-11e8-8bfa-f784c1c7c611:": "Vorey",
    "stop_area:SNC:FR::LMO:67d146c0-cb0a-11e8-8bfa-f784c1c7c611:": "Chamalières-sur-Loire",
    "stop_area:SNC:FR::LMU:85cb6110-cb0a-11e8-8bfa-f784c1c7c611:": "Lavoûte-sur-Loire",
    "stop_area:SNC:FR::LMU:85c51f80-cb0a-11e8-8bfa-f784c1c7c611:": "Retournac",
    "stop_area:SNC:FR::LMU:85c82cc0-cb0a-11e8-8bfa-f784c1c7c611:": "Saint-Vincent le Château",
    "stop_area:SNC:FR::LMU:85d217d0-cb0a-11e8-8bfa-f784c1c7c611:": "Le Puy-en-Velay",
    # Le Puy connecting bus stops (P37 to Clermont-Ferrand, P85 to Brioude)
    "stop_area:SNC:FR::LMO:a3312aa0-cb0a-11e8-8bfa-f784c1c7c611:": "Le Puy-en-Velay Lafayette",
    "stop_area:SNC:FR::LMO:8e9c4e80-cb0a-11e8-8bfa-f784c1c7c611:": "Le Puy En Velay - Hôpital E.Roux",
}

# Lines whose stops we re-discover with `--refresh-stops`.
# C18 = Lyon ↔ Saint-Étienne, P28 = Saint-Étienne ↔ Le Puy,
# P37 / P85 = Le Puy ↔ Clermont-Ferrand / Brioude (connection buses).
REFRESH_LINE_CODES = ("C18", "P28", "P37", "P85")
# Since 2026-11-24 the SNCF API is fed by NeTEx/SIRI: every referential id
# changed (prefix "SNCF:" → "SNC:", UUID-based stop_areas, no date in vj ids).
AURA_NETWORK_ID = "network:SNC:FR:Network::68C98CEB-E665-4AEE-B3BC-075984C5278E:"

# How far back each run looks. 4h covers the 2h cron interval with overlap.
LOOKBACK_HOURS = 4

# Page size for departures/arrivals (Navitia caps around 1000).
PAGE_COUNT = 500

# When fetching disruption reasons, look back a bit further than the collection
# window so late-arriving trains that were disrupted earlier still get tagged.
DISRUPTION_LOOKBACK_HOURS = 12
DISRUPTION_PAGE_COUNT = 200
DISRUPTION_MAX_PAGES = 15  # safety cap: ~3000 disruptions

SLEEP_BETWEEN_CALLS_S = 0.25
MAX_RETRIES = 5
RETRY_BASE_DELAY_S = 2.0


def api_key() -> str:
    key = os.environ.get("SNCF_API_KEY")
    if not key:
        sys.exit("Missing SNCF_API_KEY env var.")
    return key


def get_json(url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    auth = HTTPBasicAuth(api_key(), "")
    for attempt in range(MAX_RETRIES):
        resp = requests.get(url, params=params, auth=auth, timeout=30)
        if resp.status_code == 200:
            time.sleep(SLEEP_BETWEEN_CALLS_S)
            return resp.json()
        if resp.status_code in (429, 500, 502, 503, 504):
            delay = RETRY_BASE_DELAY_S * (2**attempt)
            print(f"  HTTP {resp.status_code}, retry in {delay:.1f}s", file=sys.stderr)
            time.sleep(delay)
            continue
        resp.raise_for_status()
    raise RuntimeError(f"Failed after {MAX_RETRIES} retries: {url}")


def parse_dt(s: str | None) -> datetime | None:
    """Navitia local datetimes look like '20260623T184500'."""
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y%m%dT%H%M%S")
    except ValueError:
        return None


def normalize_vj_id(vj_id: str) -> str:
    """Strip the ":RealTime:UUID" suffix that Navitia appends to a train each
    time its realtime state changes. That suffix is a modification annotation,
    not a different train. Works for both the legacy format
    (vehicle_journey:SNCF:DATE:NUMBER:OP:MODE) and the NeTEx one
    (vehicle_journey:SNC:FR:ServiceJourney::SN<number>FERRE_<id>)."""
    return vj_id.split(":RealTime:")[0]


def dated_vj_id(vj_id: str, service_date: str) -> str:
    """NeTEx vj ids carry no date and are reused across days, so suffix the
    service date to keep one id per circulation (the legacy ids embedded it)."""
    if not vj_id or vj_id.startswith("vehicle_journey:SNCF:"):
        return vj_id
    return f"{vj_id}@{service_date}"


def trip_key(vj_id: str) -> str:
    """Drop the leading ``vehicle_journey:`` prefix and our ``@date`` suffix so
    the id matches the trip ids used by the /disruptions endpoint."""
    vj_id = vj_id.split("@")[0]
    if vj_id.startswith("vehicle_journey:"):
        return vj_id[len("vehicle_journey:") :]
    return vj_id


def strip_city(direction: str) -> str:
    """NeTEx directions read 'Firminy (Firminy)': drop the trailing city."""
    return re.sub(r"\s*\([^()]*\)$", "", direction or "")


def fetch_disruption_reasons(from_dt: datetime) -> dict[str, dict[str, str]]:
    """Query /disruptions over the window covering our collection period and
    return ``{trip_id → {'effect': str, 'reason': str}}`` for every disrupted
    trip. Uses the first non-empty message text as the human-readable reason
    (e.g. "Incident lors de la préparation du train")."""
    since_dt = from_dt - timedelta(hours=DISRUPTION_LOOKBACK_HOURS)
    since = since_dt.strftime("%Y%m%dT%H%M%S")
    until = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)).strftime("%Y%m%dT%H%M%S")
    reasons: dict[str, dict[str, str]] = {}
    url: str | None = f"{API_BASE}/disruptions"
    params: dict[str, Any] | None = {
        "since": since,
        "until": until,
        "count": DISRUPTION_PAGE_COUNT,
    }
    pages = 0
    while url and pages < DISRUPTION_MAX_PAGES:
        data = get_json(url, params=params)
        for d in data.get("disruptions", []):
            effect = (d.get("severity") or {}).get("effect", "")
            msg = next(
                (m.get("text", "") for m in d.get("messages", []) if m.get("text")),
                "",
            )
            # Since the NeTEx/SIRI switch (2026-11-24) messages are always
            # empty here; keep the effect anyway (analyze.py relies on
            # ADDITIONAL_SERVICE) and take the text from the SIRI SX feed.
            reason = msg[:250]
            for io in d.get("impacted_objects", []):
                pt = io.get("pt_object") or {}
                if pt.get("embedded_type") != "trip":
                    continue
                tid = pt.get("id", "")
                prev = reasons.get(tid)
                # Keep the first reason seen per trip, but let a later entry
                # with text replace an earlier text-less one.
                if prev is None or (not prev["reason"] and reason):
                    reasons[tid] = {"effect": effect, "reason": reason}
        next_link = next(
            (l["href"] for l in data.get("links", []) if l.get("type") == "next"),
            None,
        )
        url = next_link
        params = None
        pages += 1
    return reasons


# Passenger-information feed (SIRI Lite Situation Exchange) republished by
# transport.data.gouv.fr. Since 2026-11-24 it is the only place where SNCF
# still exposes the human-readable cause of a delay ("Cause : ...").
SX_FEED_URL = "https://proxy.transport.data.gouv.fr/resource/sncf-siri-lite-situation-exchange"
SIRI_NS = "{http://www.siri.org.uk/siri}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
SX_RELEVANT = re.compile(r"retard|supprim|dessert pas|modifi|terminus|origine|cause", re.I)


def _sx_effect(text: str) -> str:
    t = text.lower()
    if "supprim" in t:
        return "NO_SERVICE"
    if "dessert pas" in t or "terminus" in t or "origine" in t:
        return "REDUCED_SERVICE"
    if "retard" in t:
        return "SIGNIFICANT_DELAYS"
    return "OTHER_EFFECT"


def fetch_sx_reasons(dates: set[str]) -> dict[tuple[str, str], dict[str, str]]:
    """Return ``{(train_number, YYYY-MM-DD) → {'effect', 'reason'}}`` from the
    SIRI SX feed, for situations that target specific trains and talk about
    a delay, a cancellation or a modified service. When several situations
    hit the same train/day, prefer one stating an explicit cause, then the
    one with the shortest validity (most specific)."""
    resp = requests.get(SX_FEED_URL, timeout=60)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    best: dict[tuple[str, str], tuple[tuple, dict[str, str]]] = {}
    for sit in root.iter(f"{SIRI_NS}PtSituationElement"):
        trains = {(e.text or "").strip() for e in sit.iter(f"{SIRI_NS}TrainNumberRef")} - {""}
        if not trains:
            continue

        def fr(tag: str) -> str:
            return next(
                ((e.text or "").strip() for e in sit.findall(f"{SIRI_NS}{tag}") if e.get(XML_LANG) == "FR"),
                "",
            )

        summary, desc = fr("Summary"), fr("Description")
        text = f"{summary}\n{desc}"
        if not SX_RELEVANT.search(text):
            continue
        cause = re.search(r"(?:Cause|motif suivant)\s*:\s*(.+)", desc)
        if cause:
            reason = cause.group(1).strip()
        else:
            reason = next((p.strip() for p in desc.split("\n") if p.strip()), summary)
        if not reason:
            continue
        start = sit.findtext(f"{SIRI_NS}ValidityPeriod/{SIRI_NS}StartTime") or ""
        end = sit.findtext(f"{SIRI_NS}ValidityPeriod/{SIRI_NS}EndTime") or ""
        start_d, end_d = start[:10] or "0000-00-00", end[:10] or "9999-99-99"
        days = [d for d in dates if start_d <= d <= end_d]
        if not days:
            continue
        span = (datetime.fromisoformat(end).timestamp() - datetime.fromisoformat(start).timestamp()) if start and end else float("inf")
        rank = (0 if cause else 1, span)
        info = {"effect": _sx_effect(text), "reason": reason[:250]}
        for train in trains:
            for d in days:
                k = (train, d)
                if k not in best or rank < best[k][0]:
                    best[k] = (rank, info)
    return {k: v for k, (_, v) in best.items()}


def delay_seconds(scheduled: datetime | None, realtime: datetime | None) -> int | None:
    if scheduled is None or realtime is None:
        return None
    return int((realtime - scheduled).total_seconds())


def fetch_stops(
    path: str,
    key: str,
    stop_id: str,
    stop_name: str,
    from_dt: str,
    kind: str,
    run_ts: str,
    freshness: str = "realtime",
) -> Iterator[dict[str, Any]]:
    """Page through a departures or arrivals endpoint."""
    params = {
        "from_datetime": from_dt,
        "data_freshness": freshness,
        "count": PAGE_COUNT,
        "depth": 0,
    }
    url: str | None = f"{API_BASE}/stop_areas/{stop_id}/{path}"
    while url:
        data = get_json(url, params=params)
        for item in data.get(key, []):
            sdt = item.get("stop_date_time") or {}
            base_dep = parse_dt(sdt.get("base_departure_date_time"))
            real_dep = parse_dt(sdt.get("departure_date_time"))
            base_arr = parse_dt(sdt.get("base_arrival_date_time"))
            real_arr = parse_dt(sdt.get("arrival_date_time"))
            di = item.get("display_informations") or {}
            links = item.get("links") or []
            vj_id = normalize_vj_id(
                next((l.get("id", "") for l in links if l.get("type") == "vehicle_journey"), "")
            )
            service_dt = base_dep or base_arr
            if service_dt:
                vj_id = dated_vj_id(vj_id, service_dt.date().isoformat())
            # Yield one row for the arrival side and one for the departure side
            # when both are available (intermediate stops have both).
            common = {
                "run_ts": run_ts,
                "vj_id": vj_id,
                # NeTEx: headsign is now the destination, the train number
                # moved to trip_short_name.
                "train_name": di.get("trip_short_name") or di.get("headsign") or di.get("name") or "",
                "line_name": di.get("commercial_mode") or di.get("name") or "",
                "line_code": di.get("code") or "",
                "direction": strip_city(di.get("direction") or ""),
                "stop_id": stop_id,
                "stop_name": stop_name,
                "freshness": sdt.get("data_freshness"),
                "kind_origin": kind,  # "departures" or "arrivals" call origin
                "cancelled": False,
            }
            # If arrival and departure times match (terminus stop with no dwell
            # time), pick the kind by which endpoint we called — /departures
            # implies an origin (dep), /arrivals implies a terminus (arr).
            single_time = (
                base_dep is not None
                and base_arr is not None
                and base_dep == base_arr
            )
            emit_dep = base_dep is not None and (not single_time or kind == "dep_origin")
            emit_arr = base_arr is not None and (not single_time or kind == "arr_origin")
            if emit_dep:
                yield {
                    **common,
                    "kind": "dep",
                    "base_dt": base_dep.isoformat(),
                    "realtime_dt": real_dep.isoformat() if real_dep else None,
                    "delay_sec": delay_seconds(base_dep, real_dep),
                }
            if emit_arr:
                yield {
                    **common,
                    "kind": "arr",
                    "base_dt": base_arr.isoformat(),
                    "realtime_dt": real_arr.isoformat() if real_arr else None,
                    "delay_sec": delay_seconds(base_arr, real_arr),
                }
        next_link = next(
            (l["href"] for l in data.get("links", []) if l.get("type") == "next"),
            None,
        )
        url = next_link
        params = None


def collect_window(from_dt: datetime, target_date: date) -> pathlib.Path:
    run_ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    from_str = from_dt.strftime("%Y%m%dT%H%M%S")
    out_dir = pathlib.Path("data")
    out_dir.mkdir(exist_ok=True)
    out_file = out_dir / f"{target_date.isoformat()}.jsonl.gz"

    def quality(r: dict) -> tuple:
        if r.get("cancelled"):
            return (0, r.get("run_ts", ""))
        if r.get("freshness") == "realtime":
            return (2, r.get("run_ts", ""))
        return (1, r.get("run_ts", ""))

    # Load existing observations (dedupe key: vj_id|stop_id|kind|base_dt).
    # Normalize vj_ids at load so older rows written before the fix get merged
    # with the canonical ID. Prefer realtime > base_schedule > cancelled when
    # multiple historical rows collapse to the same key.
    existing: dict[tuple, dict[str, Any]] = {}
    if out_file.exists():
        with gzip.open(out_file, "rt", encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                row["vj_id"] = normalize_vj_id(row["vj_id"])
                key = (row["vj_id"], row["stop_id"], row["kind"], row["base_dt"])
                prev = existing.get(key)
                if prev is None or quality(row) > quality(prev):
                    existing[key] = row

    new_rows = 0
    updated_rows = 0
    cancelled_rows = 0
    api_calls = 0
    events_seen = 0
    for stop_id, stop_name in STOPS.items():
        for path, key, kind in (("departures", "departures", "dep_origin"), ("arrivals", "arrivals", "arr_origin")):
            # Fetch both base_schedule and realtime so we can detect trains
            # that vanished from the realtime feed (i.e. cancellations).
            rt_rows = list(fetch_stops(path, key, stop_id, stop_name, from_str, kind, run_ts, "realtime"))
            base_rows = list(fetch_stops(path, key, stop_id, stop_name, from_str, kind, run_ts, "base_schedule"))
            api_calls += 2
            events_seen += len(rt_rows) + len(base_rows)

            rt_keys = {(r["vj_id"], r["stop_id"], r["kind"], r["base_dt"]) for r in rt_rows}

            def merge(row: dict, *, cancelled: bool) -> None:
                nonlocal new_rows, updated_rows, cancelled_rows
                if row["base_dt"][:10] != target_date.isoformat():
                    return
                row = dict(row)
                if cancelled:
                    row["cancelled"] = True
                    row["freshness"] = "cancelled"
                    row["realtime_dt"] = None
                    row["delay_sec"] = None
                k = (row["vj_id"], row["stop_id"], row["kind"], row["base_dt"])
                prev = existing.get(k)
                # Preserve the disruption reason from a previous run: the
                # /disruptions endpoint has a shorter lookback than the
                # collection window, so an old row's reason should not be
                # dropped by a fresh row that hasn't been re-enriched yet.
                if prev and prev.get("disruption_reason") and not row.get("disruption_reason"):
                    row["disruption_reason"] = prev["disruption_reason"]
                    row["disruption_effect"] = prev.get("disruption_effect", "")
                if prev is None:
                    existing[k] = row
                    new_rows += 1
                    if cancelled:
                        cancelled_rows += 1
                    return
                # Cancellation observed for the first time → upgrade.
                if cancelled and not prev.get("cancelled"):
                    existing[k] = row
                    updated_rows += 1
                    cancelled_rows += 1
                    return
                # Realtime observation of a previously cancelled or base row → upgrade.
                if not cancelled and (prev.get("cancelled") or prev.get("freshness") == "base_schedule") and row.get("freshness") == "realtime":
                    existing[k] = row
                    updated_rows += 1
                    return
                if (
                    not cancelled
                    and prev.get("freshness") == row.get("freshness")
                    and row.get("delay_sec") != prev.get("delay_sec")
                ):
                    existing[k] = row
                    updated_rows += 1

            for row in rt_rows:
                merge(row, cancelled=False)
            for row in base_rows:
                k = (row["vj_id"], row["stop_id"], row["kind"], row["base_dt"])
                merge(row, cancelled=(k not in rt_keys))

    # Enrich rows with delay reasons from /disruptions.
    try:
        disruption_reasons = fetch_disruption_reasons(from_dt)
        api_calls += 1  # rough count; internally paginates
    except Exception as e:
        print(f"  Warn: disruption fetch failed ({e}); skipping reason enrichment", file=sys.stderr)
        disruption_reasons = {}
    try:
        sx_reasons = fetch_sx_reasons({r["base_dt"][:10] for r in existing.values() if r.get("base_dt")})
    except Exception as e:
        print(f"  Warn: SIRI SX fetch failed ({e}); skipping SX reasons", file=sys.stderr)
        sx_reasons = {}
    enriched = 0
    for row in existing.values():
        nav = disruption_reasons.get(trip_key(row["vj_id"])) or {}
        sx = sx_reasons.get((row.get("train_name", ""), (row.get("base_dt") or "")[:10])) or {}
        if not nav and not sx:
            continue
        info = {
            "effect": nav.get("effect") or sx.get("effect", ""),
            "reason": nav.get("reason") or sx.get("reason", "") or row.get("disruption_reason", ""),
        }
        if row.get("disruption_reason") != info["reason"] or row.get("disruption_effect") != info["effect"]:
            row["disruption_effect"] = info["effect"]
            row["disruption_reason"] = info["reason"]
            enriched += 1

    with gzip.open(out_file, "wt", encoding="utf-8") as f:
        for row in existing.values():
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(
        f"{run_ts}: {api_calls} API calls, {events_seen} events seen, "
        f"{len(existing)} rows total ({new_rows} new, {updated_rows} updated, "
        f"{cancelled_rows} cancelled, {enriched} reasons added) → {out_file}"
    )

    # Silent-failure detection: during operational hours we should always see
    # some events. Zero events with non-zero calls means the API returned
    # empty everywhere — likely an outage or a quota issue.
    paris_hour = (datetime.now(timezone.utc) + timedelta(hours=2)).hour
    if api_calls > 0 and events_seen == 0 and 5 <= paris_hour <= 23:
        sys.exit(
            f"FAIL: 0 events from {api_calls} API calls at {paris_hour}h Paris "
            "(operational hours) — suspected outage or quota issue."
        )

    return out_file


def refresh_stops() -> None:
    """Re-query line stops and print an updated STOPS dict."""
    lines = get_json(f"{API_BASE}/networks/{AURA_NETWORK_ID}/lines", params={"count": 100, "depth": 2})
    targets = [l for l in lines.get("lines", []) if l.get("code") in REFRESH_LINE_CODES]
    seen: dict[str, str] = {}
    for line in targets:
        data = get_json(f"{API_BASE}/lines/{line['id']}/stop_areas", params={"count": 200})
        for sa in data.get("stop_areas", []):
            name = sa.get("name", "")
            # Drop bus and roadside stops by naming convention.
            if any(t in name.lower() for t in ("gare routière", "r.d.", "rd1084", "tcl", "parking")):
                continue
            seen[sa["id"]] = name
    print("STOPS: dict[str, str] = {")
    for sid, name in sorted(seen.items()):
        print(f'    "{sid}": "{name}",')
    print("}")


def main() -> None:
    if "--refresh-stops" in sys.argv:
        refresh_stops()
        return

    now_paris = datetime.now(timezone.utc) + timedelta(hours=2)  # Approx Europe/Paris in summer
    if "--backfill" in sys.argv:
        from_dt = now_paris.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        from_dt = now_paris - timedelta(hours=LOOKBACK_HOURS)

    target_date = now_paris.date()
    collect_window(from_dt.replace(tzinfo=None), target_date)


if __name__ == "__main__":
    main()
