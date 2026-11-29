"""Monthly reports, yearly review and HTML dashboard.

Reads the consolidated tables built by trains.py and writes:

- reports/AAAA-MM.md     one report per month (all months regenerated)
- reports/bilan-AAAA.md  yearly review
- docs/index.html        dashboard (GitHub Pages ready, data embedded)

External references (cached in data/, refreshed when reachable):
- data/weather.csv           daily weather at Saint-Étienne (Open-Meteo)
- data/official_ter_aura.csv official monthly TER AURA regularity (SNCF open data)

Only "complete" days (see trains.py) enter the aggregates.
"""

from __future__ import annotations

import csv
import json
import pathlib
import sys
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import median

import trains as T

REPORTS_DIR = pathlib.Path("reports")
DOCS_DIR = pathlib.Path("docs")
WEATHER_FILE = T.DATA_DIR / "weather.csv"
OFFICIAL_FILE = T.DATA_DIR / "official_ter_aura.csv"

LATE = 5      # minutes — "en retard" threshold, ≥
LATE_BIG = 15  # minutes — heavy delay
# Saint-Étienne, middle of the axis.
WEATHER_LAT, WEATHER_LON = 45.44, 4.39

MONTHS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
             "août", "septembre", "octobre", "novembre", "décembre"]
WEEKDAYS_FR = ["", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
HOUR_BANDS = [
    (0, 7, "avant 7 h"),
    (7, 9, "7-9 h (pointe)"),
    (9, 16, "9-16 h"),
    (16, 19, "16-19 h (pointe)"),
    (19, 24, "après 19 h"),
]


# ───────────────────────── helpers ─────────────────────────

def f(x: str) -> float | None:
    return float(x) if x not in ("", None) else None


def month_label(m: str) -> str:
    y, mm = m.split("-")
    return f"{MONTHS_FR[int(mm) - 1]} {y}"


def pct(a: int, b: int) -> str:
    return f"{a / b * 100:.1f} %" if b else "—"


def fmt_min(v: float | None) -> str:
    if v is None:
        return "—"
    return "à l'heure" if v < 0.5 else f"{v:.0f} min"


def table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def band_of(hour: str) -> str:
    if hour == "":
        return "?"
    h = int(hour)
    return next(lbl for lo, hi, lbl in HOUR_BANDS if lo <= h < hi)


def metrics(rows: list[dict]) -> dict:
    """Regularity is computed like SNCF's: on-time trains / trains that ran,
    on the delay at the last observed stop. Cancellations are counted apart;
    `disrupted` adds them back (passenger view)."""
    n = len(rows)
    cancelled = [r for r in rows if r["cancelled"] == "1"]
    ran = [f(r["delay_term_min"]) for r in rows if r["cancelled"] == "0" and r["delay_term_min"] != ""]
    late = sum(1 for d in ran if d >= LATE)
    big = sum(1 for d in ran if d >= LATE_BIG)
    subs = [f(r["substitute_min"]) for r in cancelled if r["substitute_min"] != ""]
    lost = sum(ran) + sum(subs)
    s = sorted(ran)
    return {
        "n": n,
        "ran": len(ran),
        "cancelled": len(cancelled),
        "late": late,
        "big": big,
        "regularity": (1 - late / len(ran)) * 100 if ran else None,
        "late_pct": late / len(ran) * 100 if ran else None,
        "big_pct": big / len(ran) * 100 if ran else None,
        "cancel_pct": len(cancelled) / n * 100 if n else None,
        "disrupted_pct": (late + len(cancelled)) / n * 100 if n else None,
        "lost_min": lost,
        "p90": s[int(0.9 * (len(s) - 1))] if s else None,
        "realtime_pct": sum(1 for r in rows if r["realtime_seen"] == "1") / n * 100 if n else None,
    }


def fp(v: float | None, digits: int = 1) -> str:
    return "—" if v is None else f"{v:.{digits}f} %"


# ───────────────────────── external data ─────────────────────────

def http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "horaire-ter-report"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def refresh_weather(days: list[str]) -> dict[str, dict]:
    cache = {r["date"]: r for r in T.read_csv(WEATHER_FILE)}
    missing = sorted(d for d in days if d not in cache)
    if missing:
        fields = "temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,wind_gusts_10m_max"
        today = date.today()
        archive_end = (today - timedelta(days=6)).isoformat()
        try:
            old = [d for d in missing if d <= archive_end]
            batches = []
            if old:
                batches.append("https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode({
                    "latitude": WEATHER_LAT, "longitude": WEATHER_LON, "start_date": old[0],
                    "end_date": old[-1], "daily": fields, "timezone": "Europe/Paris"}))
            if any(d > archive_end for d in missing):
                batches.append("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
                    "latitude": WEATHER_LAT, "longitude": WEATHER_LON, "past_days": 10,
                    "forecast_days": 1, "daily": fields, "timezone": "Europe/Paris"}))
            for url in batches:
                d = http_json(url)["daily"]
                for i, day in enumerate(d["time"]):
                    if day in missing and day < today.isoformat():
                        cache[day] = {"date": day, **{k: d[k][i] for k in fields.split(",")}}
            T.write_csv(WEATHER_FILE, ["date"] + fields.split(","), [cache[k] for k in sorted(cache)])
        except Exception as e:  # network is optional
            print(f"  Warn: weather refresh failed ({e})", file=sys.stderr)
    return cache


def refresh_official() -> dict[str, dict]:
    url = ("https://ressources.data.sncf.com/api/explore/v2.1/catalog/datasets/"
           "regularite-mensuelle-ter/records?" + urllib.parse.urlencode({
               "where": 'region="Auvergne-Rhône-Alpes"', "order_by": "date desc", "limit": 36}))
    try:
        res = http_json(url)["results"]
        rows = [{
            "month": r["date"],
            "regularity": r["taux_de_regularite"],
            "programmed": r["nombre_de_trains_programmes"],
            "cancelled": r["nombre_de_trains_annules"],
        } for r in res if r.get("taux_de_regularite") is not None]
        T.write_csv(OFFICIAL_FILE, ["month", "regularity", "programmed", "cancelled"], sorted(rows, key=lambda r: r["month"]))
    except Exception as e:
        print(f"  Warn: official regularity refresh failed ({e})", file=sys.stderr)
    return {r["month"]: r for r in T.read_csv(OFFICIAL_FILE)}


def weather_bucket(w: dict | None) -> str:
    if not w:
        return "inconnue"
    g = lambda k: float(w[k]) if w.get(k) not in ("", None) else 0.0  # noqa: E731
    if g("snowfall_sum") > 0.5:
        return "neige"
    if g("temperature_2m_max") >= 32:
        return "forte chaleur (≥ 32 °C)"
    if g("temperature_2m_min") <= -3:
        return "gel (≤ -3 °C)"
    if g("wind_gusts_10m_max") >= 70:
        return "vent fort (≥ 70 km/h)"
    if g("precipitation_sum") >= 10:
        return "forte pluie (≥ 10 mm)"
    return "temps ordinaire"


# ───────────────────────── report sections ─────────────────────────

def section_overview(rows, prev_rows, official, month, days_info) -> list[str]:
    m = metrics(rows)
    out = ["## Synthèse", ""]
    comp = [d for d in days_info if d["complete"] == "1"]
    out.append(f"- **Jours exploitables** : {len(comp)} / {len(days_info)} jours collectés")
    out.append(f"- **Trains suivis** : {m['n']} dont {m['cancelled']} supprimés ({fp(m['cancel_pct'])})")
    out.append(f"- **Régularité** (arrivés avec moins de {LATE} min de retard / trains ayant circulé) : **{fp(m['regularity'])}**")
    out.append(f"- **Retards ≥ {LATE_BIG} min** : {m['big']} trains ({fp(m['big_pct'])})")
    out.append(f"- **Trains perturbés** (retard ≥ {LATE} min ou supprimés) : {fp(m['disrupted_pct'])}")
    out.append(f"- **Minutes perdues cumulées** : {m['lost_min']:.0f} min (retards au terminus + attente du train suivant en cas de suppression)")
    if prev_rows:
        pm = metrics(prev_rows)
        if pm["regularity"] is not None and m["regularity"] is not None:
            delta = m["regularity"] - pm["regularity"]
            out.append(f"- **Évolution vs mois précédent** : {delta:+.1f} pt de régularité, suppressions {fp(pm['cancel_pct'])} → {fp(m['cancel_pct'])}")
    off = official.get(month)
    if off:
        out.append(f"- **Référence officielle SNCF** (tout le TER AURA) : régularité {float(off['regularity']):.1f} %")
    out.append("")
    return out


def section_by_line(rows) -> list[str]:
    groups = defaultdict(list)
    for r in rows:
        groups[(r["line"], r["direction"])].append(r)
    body = []
    for (line, direc), rs in sorted(groups.items()):
        m = metrics(rs)
        body.append([line, direc, m["n"], fp(m["regularity"]), fp(m["big_pct"]), fp(m["cancel_pct"]), fmt_min(m["p90"])])
    return ["## Par ligne et par sens", "", table(["Ligne", "Sens", "Trains", "Régularité", f"≥ {LATE_BIG} min", "Supprimés", "P90"], body), ""]


def section_hours_weekdays(rows) -> list[str]:
    out = ["## Quand les retards se produisent", ""]
    by_band = defaultdict(list)
    for r in rows:
        by_band[band_of(r["hour"])].append(r)
    body = [[lbl, metrics(by_band[lbl])["n"], fp(metrics(by_band[lbl])["regularity"]), fp(metrics(by_band[lbl])["cancel_pct"])]
            for _, _, lbl in HOUR_BANDS if by_band.get(lbl)]
    out += ["### Par tranche horaire (départ prévu)", "", table(["Tranche", "Trains", "Régularité", "Supprimés"], body), ""]
    by_wd = defaultdict(list)
    for r in rows:
        by_wd[int(r["weekday"])].append(r)
    body = [[WEEKDAYS_FR[k], metrics(v)["n"], fp(metrics(v)["regularity"]), fp(metrics(v)["cancel_pct"])] for k, v in sorted(by_wd.items())]
    out += ["### Par jour de la semaine", "", table(["Jour", "Trains", "Régularité", "Supprimés"], body), ""]
    return out


def chronic_trains(rows, min_runs: int, top: int = 10) -> list[list]:
    groups = defaultdict(list)
    for r in rows:
        groups[(r["train"], r["direction"], r["dep_time"])].append(r)
    scored = []
    for (train, direc, dep), rs in groups.items():
        if len(rs) < min_runs:
            continue
        m = metrics(rs)
        late = [d for r in rs if r["delay_term_min"] != "" and (d := f(r["delay_term_min"])) >= LATE]
        reasons = Counter(r["reason"] for r in rs if r["reason"])
        scored.append((m["disrupted_pct"] or 0, [
            train, f"{dep} {direc}", m["n"], fp(m["disrupted_pct"], 0), fp(m["big_pct"], 0),
            m["cancelled"], fmt_min(median(late)) if late else "—",
            (reasons.most_common(1)[0][0][:60] if reasons else "—"),
        ]))
    scored.sort(key=lambda x: -x[0])
    return [row for score, row in scored[:top] if score > 0]


def section_chronic(rows, min_runs: int) -> list[str]:
    body = chronic_trains(rows, min_runs)
    if not body:
        return []
    return ["## Trains les plus souvent perturbés", "",
            f"_Trains ayant circulé au moins {min_runs} fois sur la période, classés par part de circulations en retard ≥ {LATE} min ou supprimées._", "",
            table(["Train", "Départ / sens", "Circulations", "Perturbés", f"≥ {LATE_BIG} min", "Supprimés", "Retard médian quand en retard", "Motif le plus fréquent"], body), ""]


def section_segments(seg_rows, top: int = 10) -> list[str]:
    acc = defaultdict(lambda: [0, 0.0, 0.0])
    for s in seg_rows:
        n = int(s["n"])
        a = acc[(s["from_stop"], s["to_stop"])]
        a[0] += n
        a[1] += float(s["mean_gain_min"]) * n
        a[2] += float(s["share_gain5"]) * n
    ranked = sorted(((v[1] / v[0], k, v) for k, v in acc.items() if v[0] >= 50), reverse=True)[:top]
    if not ranked:
        return []
    body = [[f"{a} → {b}", v[0], f"{mean:+.2f} min", f"{v[2] / v[0] * 100:.1f} %"] for mean, (a, b), v in ranked]
    return ["## Où le retard se forme", "",
            "_Retard moyen gagné entre deux gares consécutives (retard à l'arrivée − retard à la gare précédente). Un tronçon en tête de liste crée du retard au lieu de le subir._", "",
            table(["Tronçon", "Passages", "Retard gagné moyen", f"Part ≥ +{LATE} min"], body), ""]


def section_connections(days_info) -> list[str]:
    comp = [d for d in days_info if d["complete"] == "1"]
    cn = sum(int(d["conn_n"]) for d in comp)
    cm = sum(int(d["conn_missed"]) for d in comp)
    ln = sum(int(d["ll_n"]) for d in comp)
    if not cn and not ln:
        return []
    out = ["## Correspondances et trajet Lyon ↔ Le Puy", ""]
    out.append(f"- **Correspondances à Saint-Étienne** : {cn} analysées, {cm} ratées ({pct(cm, cn)})")
    if ln:
        out.append(f"- **Trajets Lyon ↔ Le Puy** (correspondance incluse) : {ln} — arrivés avec ≥ {LATE} min : "
                   f"{pct(sum(int(d['ll_over5']) for d in comp), ln)}, ≥ {LATE_BIG} min : {pct(sum(int(d['ll_over15']) for d in comp), ln)}, "
                   f"correspondance ratée : {pct(sum(int(d['ll_missed']) for d in comp), ln)}")
    out.append("")
    return out


def section_reasons(rows, top: int = 10) -> list[str]:
    c = Counter(r["reason"] for r in rows if r["reason"] and (r["cancelled"] == "1" or (f(r["delay_term_min"]) or 0) >= LATE))
    if not c:
        return ["## Motifs", "", "_Aucun motif disponible sur la période (voir « Qualité des données »)._", ""]
    return ["## Motifs des perturbations", "", table(["Trains", "Motif"], [[n, m[:110]] for m, n in c.most_common(top)]), ""]


def section_weather(rows_by_day, weather) -> list[str]:
    groups = defaultdict(list)
    ndays = Counter()
    for day, rs in rows_by_day.items():
        b = weather_bucket(weather.get(day))
        groups[b].extend(rs)
        ndays[b] += 1
    if len(groups) <= 1:
        return []
    body = [[b, ndays[b], fp(metrics(rs)["regularity"]), fp(metrics(rs)["cancel_pct"])] for b, rs in sorted(groups.items(), key=lambda x: -ndays[x[0]])]
    return ["## Météo et régularité", "", "_Météo journalière à Saint-Étienne (Open-Meteo). Un jour est classé dans la première catégorie qui s'applique._", "",
            table(["Météo du jour", "Jours", "Régularité", "Supprimés"], body), ""]


def section_days(days_info, rows_by_day, events) -> list[str]:
    body = []
    for d in days_info:
        m = metrics(rows_by_day.get(d["date"], []))
        flag = "" if d["complete"] == "1" else "⚠️ incomplet"
        body.append([d["date"], d["day_type"], m["n"], m["cancelled"], fp(m["regularity"]), fmt_min(m["p90"]),
                     " ".join(x for x in (flag, d["events"]) if x)])
    out = ["## Jour par jour", "", table(["Jour", "Type", "Trains", "Supprimés", "Régularité", "P90", "Note"], body), ""]
    seen = [e for e in events if any(e["date"] <= d["date"] <= e.get("end", e["date"]) for d in days_info)]
    if seen:
        out += ["**Événements :**"] + [f"- **{e['date']}{(' → ' + e['end']) if e.get('end') else ''}** ({e['kind']}) — {e['long']}" for e in seen] + [""]
    return out


def section_quality(days_info, rows) -> list[str]:
    inc = [d for d in days_info if d["complete"] != "1"]
    m = metrics(rows)
    out = ["## Qualité des données", ""]
    out.append(f"- Jours exclus des agrégats (collecte incomplète) : {', '.join(d['date'] for d in inc) or 'aucun'}")
    out.append(f"- Trains avec au moins une observation temps réel : {fp(m['realtime_pct'])}. Les autres sont comptés à l'heure faute d'information (hypothèse : la SNCF ne publie du temps réel que pour les trains perturbés).")
    out.append(f"- Retards SNCF arrondis à 5 min : un train « en retard » a au moins 5 min annoncées. La régularité officielle (référence) porte sur tout le TER AURA, au terminus.")
    out.append("")
    return out


# ───────────────────────── builders ─────────────────────────

def build_month(month, trains, days, segments, official, weather, events, prev_month) -> str:
    days_m = [d for d in days if d["date"][:7] == month]
    complete = {d["date"] for d in days_m if d["complete"] == "1"}
    rows = [t for t in trains if t["date"] in complete]
    prev_complete = {d["date"] for d in days if d["date"][:7] == prev_month and d["complete"] == "1"}
    prev_rows = [t for t in trains if t["date"] in prev_complete]
    rows_by_day = defaultdict(list)
    for t in trains:
        if t["date"][:7] == month:
            rows_by_day[t["date"]].append(t)
    lines = [f"# TER Lyon ↔ Saint-Étienne ↔ Le Puy — {month_label(month)}", "",
             f"_Généré le {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}. Retard mesuré à la dernière gare observée sur l'axe. "
             f"[Tableau de bord](https://antoinerep.github.io/horaire-ter/) · [Bilan annuel](bilan-{month[:4]}.md)_", ""]
    lines += section_overview(rows, prev_rows, official, month, days_m)
    lines += section_by_line(rows)
    lines += section_hours_weekdays(rows)
    lines += section_chronic(rows, min_runs=8)
    lines += section_segments([s for s in segments if s["month"] == month])
    lines += section_connections(days_m)
    lines += section_reasons(rows)
    lines += section_days(days_m, rows_by_day, events)
    lines += section_quality(days_m, rows)
    return "\n".join(lines)


def build_year(year, trains, days, segments, official, weather, events) -> str:
    days_y = [d for d in days if d["date"][:4] == year]
    complete = {d["date"] for d in days_y if d["complete"] == "1"}
    rows = [t for t in trains if t["date"] in complete]
    by_month = defaultdict(list)
    for t in rows:
        by_month[t["month"]].append(t)
    body = []
    for mth, rs in sorted(by_month.items()):
        m = metrics(rs)
        dm = [d for d in days_y if d["date"][:7] == mth and d["complete"] == "1"]
        cn = sum(int(d["conn_n"]) for d in dm)
        cm = sum(int(d["conn_missed"]) for d in dm)
        off = official.get(mth)
        body.append([f"[{month_label(mth)}]({mth}.md)", len(dm), m["n"], fp(m["regularity"]),
                     f"{float(off['regularity']):.1f} %" if off else "—", fp(m["big_pct"]), fp(m["cancel_pct"]),
                     f"{m['lost_min']:.0f}", pct(cm, cn)])
    rows_by_day = defaultdict(list)
    for t in rows:
        rows_by_day[t["date"]].append(t)
    m = metrics(rows)
    lines = [f"# Bilan {year} — TER Lyon ↔ Saint-Étienne ↔ Le Puy", "",
             f"_Généré le {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}. Période couverte : {min(complete, default='—')} → {max(complete, default='—')} "
             f"({len(complete)} jours exploitables). [Tableau de bord](https://antoinerep.github.io/horaire-ter/)_", "",
             "## Synthèse", "",
             f"- **Trains suivis** : {m['n']} — régularité **{fp(m['regularity'])}**, retards ≥ {LATE_BIG} min {fp(m['big_pct'])}, supprimés {fp(m['cancel_pct'])}",
             f"- **Minutes perdues cumulées** : {m['lost_min']:.0f} min (≈ {m['lost_min'] / 60:.0f} h)", "",
             "## Mois par mois", "",
             table(["Mois", "Jours", "Trains", "Régularité", "Officiel TER AURA", f"≥ {LATE_BIG} min", "Supprimés", "Minutes perdues", "Corresp. ratées"], body), ""]
    lines += section_by_line(rows)
    lines += section_hours_weekdays(rows)
    lines += section_chronic(rows, min_runs=15)
    lines += section_segments([s for s in segments if s["month"][:4] == year])
    lines += section_weather(rows_by_day, weather)
    lines += section_reasons(rows, top=15)
    ruptures = [e for e in events if e["date"][:4] == year and e["kind"] in ("rupture", "collecte")]
    if ruptures:
        lines += ["## Ruptures de série", ""] + [f"- **{e['date']}** — {e['long']}" for e in ruptures] + [""]
    return "\n".join(lines)


def build_dashboard(trains, days, segments, official, events) -> str:
    complete = {d["date"] for d in days if d["complete"] == "1"}
    rows = [t for t in trains if t["date"] in complete]
    weekly = defaultdict(list)
    for t in rows:
        y, w, _ = date.fromisoformat(t["date"]).isocalendar()
        weekly[f"{y}-W{w:02d}"].append(t)
    wk = [{"week": k, **{x: metrics(v)[x] for x in ("regularity", "cancel_pct", "big_pct", "n")}} for k, v in sorted(weekly.items())]
    by_day = defaultdict(list)
    for t in trains:
        by_day[t["date"]].append(t)
    cal = [{"date": d["date"], "complete": d["complete"] == "1", "events": d["events"],
            "disrupted": metrics(by_day.get(d["date"], []))["disrupted_pct"], "n": int(d["trains"])} for d in days]
    by_band = defaultdict(list)
    for t in rows:
        by_band[band_of(t["hour"])].append(t)
    hours = [{"band": lbl, "late_pct": metrics(by_band[lbl])["late_pct"], "cancel_pct": metrics(by_band[lbl])["cancel_pct"]}
             for _, _, lbl in HOUR_BANDS if by_band.get(lbl)]
    months = sorted({t["month"] for t in rows})
    off = [{"month": m, "regularity": float(official[m]["regularity"])} for m in months if m in official]
    data = {
        "generated": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}",
        "summary": metrics(rows),
        "weekly": wk, "calendar": cal, "hours": hours, "official": off,
        "chronic": chronic_trains(rows, min_runs=15, top=15),
        "events": [e for e in events if e["kind"] in ("rupture", "collecte", "meteo", "greve", "anomalie", "travaux", "incident")],
        "late": LATE, "late_big": LATE_BIG,
    }
    tpl = (pathlib.Path(__file__).parent / "dashboard_template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return tpl.replace("/*__DATA__*/null", payload)


def main() -> None:
    trains = T.read_csv(T.TRAINS_FILE)
    days = T.read_csv(T.DAYS_FILE)
    segments = T.read_csv(T.SEGMENTS_FILE)
    if not trains:
        sys.exit("No data/trains.csv.gz — run trains.py first.")
    events = T.load_events()
    official = refresh_official()
    weather = refresh_weather([d["date"] for d in days])
    REPORTS_DIR.mkdir(exist_ok=True)
    DOCS_DIR.mkdir(exist_ok=True)
    months = sorted({d["date"][:7] for d in days})
    for i, m in enumerate(months):
        prev = months[i - 1] if i else ""
        (REPORTS_DIR / f"{m}.md").write_text(build_month(m, trains, days, segments, official, weather, events, prev), encoding="utf-8")
    for y in sorted({m[:4] for m in months}):
        (REPORTS_DIR / f"bilan-{y}.md").write_text(build_year(y, trains, days, segments, official, weather, events), encoding="utf-8")
    (DOCS_DIR / "index.html").write_text(build_dashboard(trains, days, segments, official, events), encoding="utf-8")
    print(f"Wrote {len(months)} monthly reports, yearly review(s) and docs/index.html")


if __name__ == "__main__":
    main()
