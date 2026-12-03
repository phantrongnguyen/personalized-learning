"""Prioritize support actions only from matching model and observation evidence."""

import logging
from math import isclose

from anyio import to_thread
from fastapi import HTTPException
from pydantic import ValidationError

from ml.explanation import explain_prediction
from schemas.prediction import PredictionProvenance
from services.model_registry import RUNTIME_KEY, model_registry
from services.student_learning_indicators import comparison_for
from services.support_suggestions import confirmed_support_window, validated_assessment_details

logger = logging.getLogger(__name__)

PROGRESS = ("assessments_submitted_to_t", "late_submissions_to_t", "submission_rate")
ACTIVITY = ("total_clicks_to_t", "clicks_resource_to_t", "clicks_url_to_t", "active_days_to_t",
            "active_day_ratio", "days_since_last_activity", "clicks_recent_7", "clicks_recent_30")
EPSILON = 1e-6


def unavailable(message):
    return {"status": "insufficient_data", "message": message, "steps": [], "factors": []}


async def build_student_support_plan(snapshot, presentation, run, model):
    if not model or not run.inference_context:
        return unavailable("Chưa có bản giải thích đã xác minh cho lần dự báo này.")
    try:
        provenance = PredictionProvenance.model_validate(run.inference_context)
    except ValidationError:
        return unavailable("Chưa có bản giải thích đã xác minh cho lần dự báo này.")
    runtime = (model.metadata_json or {}).get(RUNTIME_KEY)
    if not (run.snapshot_id == snapshot.id and run.model_id == model.id and isinstance(runtime, dict)
            and provenance.model_id == model.id and provenance.model_version == model.version
            and provenance.model_sha256 == runtime.get("model_sha256")
            and provenance.threshold == model.threshold and provenance.positive_label == 1
            and provenance.cutoff_fraction == model.cutoff_fraction == .75):
        return unavailable("Chưa xác minh được mô hình và dữ liệu của lần dự báo này.")

    try:
        artifact = await model_registry._pinned(model)
        inputs = provenance.features.model_dump()
        explanation = await to_thread.run_sync(explain_prediction, artifact, inputs, run.risk_probability)
    except (HTTPException, ValueError, KeyError, TypeError):
        logger.warning("Cannot verify support-plan explanation for prediction %s", run.id, exc_info=True)
        return unavailable("Chưa xác minh được bản giải thích của lần dự báo này.")
    return prioritize_student_support(snapshot, presentation, inputs, explanation["contributions"])


def prioritize_student_support(snapshot, presentation, inputs, contributions):
    window, failure = confirmed_support_window(snapshot, presentation)
    if failure:
        return unavailable(failure[1][0])
    metadata, cutoff_day, _, historical = window
    progress = sum(contributions[name] for name in PROGRESS)
    activity = sum(contributions[name] for name in ACTIVITY)
    factors = [
        {"label": "Tiến độ bài nộp", "contribution": progress},
        {"label": "Tương tác học tập", "contribution": activity},
    ]

    def matches(columns):
        return all(type(getattr(snapshot, name, None)) in (int, float)
                   and isclose(getattr(snapshot, name), inputs[name], rel_tol=0, abs_tol=EPSILON)
                   for name in columns)

    candidates = []

    def add(key, title, evidence, action, follow_up, priority, influence, metric_keys):
        candidates.append((priority, -influence, {
            "id": key, "title": title, "evidence": evidence, "action": action, "follow_up": follow_up,
            "metric_keys": metric_keys,
        }))

    activity_verified = metadata.get("activity_complete") is True and matches(ACTIVITY)
    details = None
    if metadata.get("assessments_complete") is True and matches(PROGRESS):
        details = validated_assessment_details(snapshot, metadata, cutoff_day)

    if activity > EPSILON and activity_verified:
        total, recent_7, recent_30, gap = (
            snapshot.total_clicks_to_t, snapshot.clicks_recent_7, snapshot.clicks_recent_30,
            snapshot.days_since_last_activity,
        )
        if 0 == recent_7 <= recent_30 <= total and total > 0 and gap >= 7:
            # A long gap is a prerequisite check, not a finding about the student's study habits.
            if recent_30 == 0 and gap >= 30:
                add("check-learning-context", "Xác minh tình trạng học",
                    f"Không ghi nhận click trong 30 ngày đến mốc quan sát; lần hoạt động cuối cách {gap} ngày.",
                    "Kiểm tra xem bạn có đang học ngoài hệ thống hay gặp trở ngại khi truy cập.",
                    "Ghi nhận điều cần hỗ trợ trước khi chọn việc học tiếp theo.", 0, activity,
                    ["clicks_recent_30", "days_since_last_activity"])
            elif recent_30 > 0 and gap < 30:
                add("review-recent-activity", "Đối chiếu hoạt động tuần gần nhất",
                    f"Không ghi nhận click trong 7 ngày đến mốc quan sát, nhưng có {recent_30} click trong 30 ngày.",
                    "Đối chiếu với việc học ngoài hệ thống và kiểm tra xem có trở ngại truy cập không.",
                    "Xác nhận hoạt động nào còn cần hỗ trợ.", 1, activity,
                    ["clicks_recent_7", "clicks_recent_30"])

    if progress > EPSILON:
        if details:
            missing = [item for item in details if item["submitted_day"] is None]
            if missing:
                labels = {"TMA": "bài giảng viên chấm", "CMA": "bài hệ thống chấm", "Exam": "bài thi"}
                items = "; ".join(
                    f'{labels.get(item["type"], "bài đánh giá")} (mã {item["id"]}, hạn ngày {item["due_day"]})'
                    for item in sorted(missing, key=lambda item: (item["due_day"], item["id"]))[:3]
                )
                suffix = f" và {len(missing) - 3} bài khác" if len(missing) > 3 else ""
                add("review-submissions", "Đối chiếu bài đến hạn",
                    f"{len(missing)}/{len(details)} bài đến hạn chưa ghi nhận nộp: {items}{suffix}.",
                    "Kiểm tra trạng thái từng bài, kể cả trường hợp đã nộp, được miễn hoặc có hạn riêng.",
                    "Xác nhận bài nào còn thiếu và còn được nộp bổ sung.", 1, progress,
                    ["submission_rate", "assessments_submitted_to_t"])
                add("plan-submission-recovery", "Lập kế hoạch hoàn thành bài còn thiếu",
                    "Chưa có xác nhận về quyền nộp bổ sung hoặc hạn nộp cá nhân.",
                    "Chỉ khi được nộp bổ sung, ưu tiên bài có hạn đã xác nhận gần nhất.",
                    "Kiểm tra lại trạng thái nộp sau khi hoàn thành.", 2, progress, ["submission_rate"])
            if snapshot.late_submissions_to_t > 0:
                add("review-submission-timing", "Rà soát lịch nộp bài",
                    f"Ghi nhận {snapshot.late_submissions_to_t} lần nộp sau hạn chung.",
                    "Đối chiếu hạn cá nhân rồi đặt một mốc làm bài trước hạn tiếp theo đã xác nhận.",
                    "Kiểm tra lần nộp tiếp theo có đúng hạn không.", 1, progress, ["late_submissions_to_t"])

    candidates.sort(key=lambda item: (item[0], item[1], item[2]["id"]))
    steps = [item[2] for item in candidates]
    indicators, reference_size = comparison_for(
        snapshot, presentation, inputs["code_module"], cutoff_day, historical,
        metadata.get("source_sha256"), activity_verified, details,
    )
    return {
        "status": "available" if steps else "no_action",
        "message": None if steps else "Chưa có căn cứ khớp với yếu tố tăng dự báo để đề xuất bước hỗ trợ.",
        "cutoff_day": cutoff_day, "historical": historical, "factors": factors, "steps": steps,
        "feature_contributions": contributions,
        "indicators": indicators, "reference_size": reference_size,
    }
