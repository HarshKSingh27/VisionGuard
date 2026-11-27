from pydantic import BaseModel


class DashboardSummary(BaseModel):
    """High-level inspection KPI counters for the authenticated user."""

    total_inspections: int
    defective_count: int
    clean_count: int
    total_defects: int


class DefectDistribution(BaseModel):
    """Aggregated count of detections per defect class."""

    class_name: str
    count: int


class InspectionTrend(BaseModel):
    """Daily inspection volume and status breakdown."""

    date: str
    count: int
    total: int
    defective: int
    clean: int


class ConfidenceSummary(BaseModel):
    """Aggregate detection confidence statistics."""

    average_confidence: float
    min_confidence: float
    max_confidence: float
