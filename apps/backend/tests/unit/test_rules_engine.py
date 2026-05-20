"""Unit tests for local healthcare intelligence execution."""
from app.services.llm import HealthcareRulesEngine


def test_rules_engine_flags_unsupported_icu_claim():
    engine = HealthcareRulesEngine()
    parsed = engine.extract(
        "District hospital claims ICU with 4 beds and 24/7 emergency care. "
        "Power supply is unreliable, there is no oxygen, and no anesthesiologist."
    )
    assert "emergencyMedicine" in parsed["specialties"]
    assert parsed["suspicious_claims"]

    validation = engine.validate(
        "Capabilities: [\"Claims ICU/intensive care capability\"]\n"
        "Infrastructure: [\"unreliable power\", \"no oxygen infrastructure\"]\n"
        "Staffing: [\"No anesthesiology coverage stated\"]"
    )
    assert validation["flags"]
    assert validation["anomaly_risk_score"] > 0.4


def test_rules_engine_generates_actionable_plan():
    engine = HealthcareRulesEngine()
    plan = engine.plan("QUERY: Where should mobile teams deploy?\nRegion: Northern")
    assert plan["recommendations"]
    assert plan["recommendations"][0]["target_region"] == "Northern"
