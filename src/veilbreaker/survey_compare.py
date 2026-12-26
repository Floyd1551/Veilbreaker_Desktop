"""Read-only comparisons of repeat survey visits."""
import json
import math
from pathlib import Path
from .survey import FLAGS, read_session
from .survey_report import report_value


def _options(step):
    """Selections with flags added after a visit was saved read as not selected."""
    options = (step or {}).get("options") or {}
    return {flag: bool(options.get(flag, False)) for flag in FLAGS} | {k: v for k, v in options.items() if k not in FLAGS}


# These keys hold LTE RSRP/RSRQ/SINR on LTE and 5G NSA (the LTE anchor) but NR SS-RSRP etc.
# on 5G SA, so values from different radio technologies are different quantities.
RAT_DEPENDENT = frozenset({"rsrp", "rsrq", "sinr", "rssi"})


def _rat(metrics):
    """'LTE' (including the NSA anchor), 'NR' (5G SA), another recorded value, or None when not recorded."""
    radio = str(metrics.get("android_radio") or metrics.get("technology") or "").upper().replace("_", " ").strip()
    if not radio:
        return None
    if "NSA" in radio or "LTE" in radio:
        return "LTE"
    if "NR" in radio or "5G" in radio:
        return "NR"
    return radio


def _step_settings(step):
    """The settings a point ran with (kept per step since reconfiguring updates planned points), or None."""
    settings = (step or {}).get("settings")
    if not isinstance(settings, dict) or not settings:
        return None
    return {k: v for k, v in settings.items() if k != "data_dir"}


def compare_visits(before, after, settings_match=False):
    """settings_match: whether the visits' creation snapshots match; used only for points saved
    without per-step settings (older surveys)."""
    if before["survey_id"] == after["survey_id"]:
        raise ValueError("Choose two different survey visits")
    if before["site_id"] != after["site_id"]:
        raise ValueError("Survey visits must belong to the same site")
    indexed = []
    for session in (before, after):
        points = {}
        for step in session["steps"]:
            name = step["label"]
            if name in points:
                raise ValueError("Point labels must be unique within each visit to match them reliably")
            points[name] = step
        indexed.append(points)
    rows = []
    point_matches = []
    for label in dict.fromkeys([*indexed[0], *indexed[1]]):
        a, b = indexed[0].get(label), indexed[1].get(label)
        reasons = []
        if a is None or b is None:
            reasons.append("Point absent from one visit")
        else:
            if a["status"] != "complete" or b["status"] != "complete":
                reasons.append("Incomplete collection")
            if _options(a) != _options(b):
                reasons.append("Test selections differ")
        if before.get("scenario") != after.get("scenario"):
            reasons.append("Scenarios differ")
        sa, sb = _step_settings(a), _step_settings(b)
        same = (sa == sb) if sa is not None and sb is not None else settings_match
        if a is not None and b is not None:
            point_matches.append(same)
        if not same:
            reasons.append("Settings used for this point differ or are unavailable")
        am, bm = (a or {}).get("metrics", {}), (b or {}).get("metrics", {})
        rat_a, rat_b = _rat(am), _rat(bm)
        for key in sorted(am.keys() | bm.keys()) or ["(no measurements)"]:
            # Wireless survey detail (device names, shortened addresses) stays out of comparisons.
            av, bv = report_value(key, am.get(key)), report_value(key, bm.get(key))
            numeric = all(type(v) in (int, float) and math.isfinite(v) for v in (av, bv))
            row_reasons = list(reasons)
            if key in RAT_DEPENDENT and rat_a != rat_b:
                row_reasons.append(f"Radio technology differs ({rat_a or 'not recorded'} vs {rat_b or 'not recorded'})")
            delta = bv - av if numeric and not row_reasons else None
            if delta is not None and not math.isfinite(delta):
                delta = None
            if key not in am or key not in bm:
                row_reasons.append("Measurement absent")
            elif not numeric:
                row_reasons.append("Non-numeric measurement")
            rows.append({"point": label, "metric": key, "baseline": av, "current": bv,
                         "delta": delta, "notes": "; ".join(row_reasons),
                         "baseline_run": (a or {}).get("run_id"), "current_run": (b or {}).get("run_id")})
    return {"schema_version": 1, "site_id": before["site_id"],
            "baseline": {k: before.get(k) for k in ("survey_id", "name", "created_utc", "status")},
            "current": {k: after.get(k) for k in ("survey_id", "name", "created_utc", "status")},
            "settings_match": bool(point_matches) and all(point_matches),
            "interpretation": "Delta is current minus baseline, not an improvement score. Matching settings do not establish identical antennas, devices or environmental conditions. Use the spectrum comparison tool for RF evidence.",
            "rows": rows}


def load_settings_snapshot(path):
    path = Path(path)
    try:
        value = json.loads((path.parent / "settings" / path.name).read_text(encoding="utf-8"))
        if not isinstance(value, dict) or not value:
            return None
        value.pop("data_dir", None)
        return value or None
    except (OSError, ValueError):
        return None


def compare_saved_visits(config, baseline_path, current_path):
    before = load_settings_snapshot(baseline_path)
    after = load_settings_snapshot(current_path)
    return compare_visits(read_session(config, baseline_path), read_session(config, current_path),
                          before is not None and before == after)
