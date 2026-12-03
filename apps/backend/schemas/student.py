import uuid
from datetime import datetime, date
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, ConfigDict, Field
from schemas.prediction import RiskLevel, Ratio, PredictionProvenance


class CourseReminderOut(BaseModel):
    id: str
    enrollment_id: uuid.UUID
    code_module: str
    course_name: str
    code_presentation: str
    title: str
    message: str
    pending_tasks: int
    due_date: Optional[date] = None
    days_remaining: Optional[int] = None
    state: Literal["pending", "due_soon", "overdue"]
    level: Literal["info", "warning", "danger"]


class StudentProfileDetailOut(BaseModel):
    id: uuid.UUID
    student_code: str
    full_name: str
    email: str
    gender: str
    highest_education: str
    age_band: str
    imd_band: Optional[str] = None
    region: Optional[str] = None
    disability: str
    studied_credits_total: int = 0

    model_config = ConfigDict(from_attributes=True)


class StudentCourseItemOut(BaseModel):
    enrollment_id: uuid.UUID
    code_module: str
    course_name: str
    code_presentation: str
    studied_credits: int
    final_result: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class SupportPlanFactor(BaseModel):
    label: str
    contribution: float


class SupportPlanStep(BaseModel):
    id: str
    title: str
    evidence: str
    action: str
    follow_up: str
    metric_keys: list[str] = Field(default_factory=list)


class StudentLearningIndicator(BaseModel):
    key: str
    value: float
    reference: float | None = None
    observations: int | None = None


class StudentSupportPlanOut(BaseModel):
    status: Literal["available", "no_action", "insufficient_data"]
    cutoff_day: int | None = None
    historical: bool = False
    message: str | None = None
    factors: list[SupportPlanFactor]
    feature_contributions: dict[str, float] = Field(default_factory=dict)
    steps: list[SupportPlanStep]
    indicators: list[StudentLearningIndicator] = Field(default_factory=list)
    reference_size: int | None = None


class RiskPredictionOut(BaseModel):
    enrollment_id: uuid.UUID
    code_module: str
    cutoff_stage: Optional[str] = None
    risk_probability: Ratio | None = None
    risk_level: RiskLevel = "NOT_PREDICTED"
    model_version: Optional[str] = None
    predicted_at: Optional[datetime] = None
    snapshot_id: Optional[uuid.UUID] = None
    prediction_run_id: Optional[uuid.UUID] = None
    provenance: PredictionProvenance | None = None
    provenance_status: Literal["VERIFIED", "LEGACY_UNVERIFIED", "NOT_PREDICTED"]
    pedagogical_recommendations: List[str] = []
    support_plan: StudentSupportPlanOut | None = None
    data_source: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class RadarDimension(BaseModel):
    metric: str
    student_value: float
    benchmark_value: float
    percentile: float


class RadarDataOut(BaseModel):
    enrollment_id: uuid.UUID
    code_module: str
    dimensions: List[RadarDimension]
    data_source: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class StudentTaskItemOut(BaseModel):
    id: uuid.UUID
    plan_id: uuid.UUID
    category: str
    priority: str
    title: str
    description: str
    target_metric: str
    is_completed: bool
    completed_at: Optional[datetime] = None
    student_feedback: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class TaskCompleteIn(BaseModel):
    enrollment_id: Optional[uuid.UUID] = None
    student_feedback: Optional[str] = Field(None, description="Ghi chú phản hồi khi hoàn thành")


class HelpRequestCreateIn(BaseModel):
    enrollment_id: Optional[uuid.UUID] = None
    target_role: Literal["ADVISOR", "LECTURER"] = Field(..., description="ADVISOR hoặc LECTURER")
    presentation_id: Optional[uuid.UUID] = None
    target_user_id: Optional[uuid.UUID] = None
    subject: str = Field(..., min_length=3)
    content: str = Field(..., min_length=5)


class HelpRequestOut(BaseModel):
    id: uuid.UUID
    target_role: str
    presentation_id: Optional[uuid.UUID] = None
    target_user_id: Optional[uuid.UUID] = None
    subject: str
    content: str
    status: str
    response_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
