"""Observed study indicators and matching OULAD reference aggregates."""

import json
from functools import lru_cache
from math import isfinite
from pathlib import Path

REFERENCE_PATH = Path(__file__).resolve().parents[1] / "artifacts/student_indicator_reference_75.json"
MIN_REFERENCE_SIZE = 15
ACTIVITY_INDICATORS = (
    "clicks_recent_7", "clicks_recent_30", "days_since_last_activity",
    "total_clicks_to_t", "clicks_resource_to_t", "clicks_url_to_t",
    "active_days_to_t", "active_day_ratio",
)
ASSESSMENT_INDICATORS = ("submission_rate", "assessments_submitted_to_t", "late_submissions_to_t")


@lru_cache(maxsize=1)
def reference_artifact():
    try:
        data = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if (isinstance(data, dict) and data.get("cutoff_fraction") == .75
            and isinstance(data.get("cohorts"), dict) and isinstance(data.get("source_sha256"), dict)):
        return data
    return {}


def comparison_for(snapshot, presentation, module, cutoff_day, historical,
                   source_hashes, activity_verified, assessment_records):
    cohort = {}
    term = getattr(presentation, "code_presentation", "") or ""
    if historical and term.startswith("OULAD_"):
        artifact = reference_artifact()
        if artifact.get("source_sha256") == source_hashes:
            cohort = artifact.get("cohorts", {}).get(f"{module}/{term.removeprefix('OULAD_')}", {})
    if cohort.get("cutoff_day") != cutoff_day or cohort.get("sample_size", 0) < MIN_REFERENCE_SIZE:
        cohort = {}

    keys = (ACTIVITY_INDICATORS if activity_verified else ()) + (
        ASSESSMENT_INDICATORS if assessment_records else ()
    )
    indicators = []
    for key in keys:
        value = getattr(snapshot, key)
        median = cohort.get("medians", {}).get(key)
        if type(value) not in (int, float) or not isfinite(value) or value < 0:
            continue
        if (type(median) not in (int, float) or not isfinite(median) or median < 0
                or (key in ("submission_rate", "active_day_ratio") and median > 1)):
            median = None
        indicators.append({
            "key": key, "value": value, "reference": median,
            "observations": len(assessment_records) if key == "submission_rate" else None,
        })
    return indicators, cohort.get("sample_size") if indicators else None
