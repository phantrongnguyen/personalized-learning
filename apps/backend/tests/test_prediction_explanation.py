"""Verify local explanations against the shipped model, not fabricated examples."""
import math
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from ml.explanation import explain_prediction
from ml.model_loader import load_model
from ml.predictor import predict
from schemas.prediction import StudentFeatures
from services.student_support_plan import prioritize_student_support
from services.support_suggestions import OULAD_SOURCES


ARTIFACT = Path(__file__).resolve().parents[1] / "artifacts/model_hco_vnls_lightgbm_cutoff75.joblib"


@pytest.fixture(scope="module")
def artifact():
    return load_model(ARTIFACT)


@pytest.mark.parametrize("code_module,clicks,submitted", [
    ("AAA", 0, 0), ("CCC", 165, 3), ("GGG", 4200, 5),
])
def test_all_17_contributions_reconstruct_prediction(artifact, code_module, clicks, submitted):
    features = StudentFeatures(
        code_module=code_module, gender="M", highest_education="HE Qualification",
        age_band="0-35", studied_credits=60, date_registration=-10,
        total_clicks_to_t=clicks, clicks_resource_to_t=0, clicks_url_to_t=0,
        active_days_to_t=3, assessments_submitted_to_t=submitted,
        late_submissions_to_t=0, active_day_ratio=.15, submission_rate=.5,
        days_since_last_activity=4, clicks_recent_7=0, clicks_recent_30=2,
    ).model_dump()
    expected = predict(artifact, features)["confidence"]
    explanation = explain_prediction(artifact, features, expected)
    assert list(explanation["contributions"]) == artifact["feature_columns"]
    assert len(explanation["contributions"]) == 17
    margin = explanation["base_margin"] + sum(explanation["contributions"].values())
    assert 1 / (1 + math.exp(-margin)) == pytest.approx(expected, abs=1e-6)
    assert 0 <= explanation["base_probability"] <= 1


def test_mismatched_recorded_probability_is_rejected(artifact):
    features = StudentFeatures(
        code_module="AAA", gender="F", highest_education="HE Qualification",
        age_band="35-55", studied_credits=60, date_registration=-10,
        **{key: 0 for key in artifact["feature_columns"][6:]},
    ).model_dump()
    probability = predict(artifact, features)["confidence"]
    with pytest.raises(ValueError, match="recorded prediction"):
        explain_prediction(artifact, features, min(probability + .01, .99999))


@pytest.mark.parametrize("active,expected_probability,expected_first,missing", [
    (True, .18319734425720186, "review-submissions", [2, 4]),
    (False, .9635843037925658, "check-learning-context", [3, 4]),
])
def test_student_plan_orders_steps_with_real_model_and_same_missing_count(
    artifact, active, expected_probability, expected_first, missing,
):
    features = StudentFeatures(
        code_module="AAA", gender="F" if active else "M",
        highest_education="HE Qualification" if active else "Post Graduate Qualification",
        age_band="35-55", studied_credits=60, date_registration=-43,
        total_clicks_to_t=2026 if active else 406, clicks_resource_to_t=15 if active else 3,
        clicks_url_to_t=41 if active else 3, active_days_to_t=113 if active else 34,
        assessments_submitted_to_t=2, late_submissions_to_t=0,
        active_day_ratio=(113 if active else 34)/201, submission_rate=.5,
        days_since_last_activity=1 if active else 85, clicks_recent_7=130 if active else 0,
        clicks_recent_30=195 if active else 0,
    ).model_dump()
    metadata = {
        "source": "OULAD processed Parquet", "source_sha256": dict.fromkeys(OULAD_SOURCES, "a" * 64),
        "timeline": "relative_course_day", "snapshot_day": 201,
        "confirmed_at": "2025-09-01T00:00:00+00:00",
        "activity_complete": True, "assessments_complete": True,
        "assessment_records": [
            {"id": index, "type": "TMA", "due_day": due, "submitted_day": None if index in missing else due}
            for index, due in enumerate((19, 54, 117, 166), start=1)
        ],
    }
    snapshot = SimpleNamespace(**features, cutoff_stage="CUTOFF_75",
        raw_features_json={"support_evidence": metadata}, created_at=datetime(2025, 9, 1, tzinfo=timezone.utc))
    presentation = SimpleNamespace(module_presentation_length=268, start_date=None)
    probability = predict(artifact, features)["confidence"]
    assert probability == pytest.approx(expected_probability)
    contributions = explain_prediction(artifact, features, probability)["contributions"]

    def plan():
        return prioritize_student_support(snapshot, presentation, features, contributions)

    result = plan()
    assert result["status"] == "available" and result["historical"] is True
    assert result["steps"][0]["id"] == expected_first
    evidence = next(step["evidence"] for step in result["steps"] if step["id"] == "review-submissions")
    assert "2/4" in evidence and all(f"mã {item}," in evidence for item in missing)
    assert result["steps"][-1]["id"] == "plan-submission-recovery"

    metadata["assessments_complete"] = False
    assert [step["id"] for step in plan()["steps"]] == ([] if active else ["check-learning-context"])
    metadata["assessments_complete"] = True
    snapshot.clicks_recent_30 += 1
    assert plan()["steps"][0]["id"] == "review-submissions"
    metadata["snapshot_day"] = 200
    assert plan()["status"] == "insufficient_data"
