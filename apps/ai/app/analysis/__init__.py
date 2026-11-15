"""The report: the gaps, the certifications, the narrative and the `analyses` row (T-033)."""

from app.analysis.certs import (
    CatalogueCert,
    CertificationReport,
    catalogue_certs,
    cert_key,
    certification_report,
)
from app.analysis.narrative import Narrative, facts_for_prompt, write_narrative
from app.analysis.plan import LearningPlan, build_learning_plan, ordered_courses
from app.analysis.report import REPORT_KEYS, build_report, span_text
from app.analysis.seniority import (
    TITLE_LEVELS,
    candidate_level,
    jd_level,
    level_for,
    seniority_delta,
)
from app.analysis.store import write_analysis

__all__ = [
    "REPORT_KEYS",
    "TITLE_LEVELS",
    "CertificationReport",
    "CatalogueCert",
    "LearningPlan",
    "Narrative",
    "build_learning_plan",
    "build_report",
    "candidate_level",
    "catalogue_certs",
    "cert_key",
    "certification_report",
    "facts_for_prompt",
    "jd_level",
    "level_for",
    "ordered_courses",
    "seniority_delta",
    "span_text",
    "write_analysis",
    "write_narrative",
]
