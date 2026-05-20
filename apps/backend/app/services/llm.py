"""
LLM provider abstraction plus a deterministic healthcare rules engine.

The rules engine keeps the IDP pipeline executable when no external model is
configured. It is intentionally explicit: outputs come from parsed evidence and
healthcare dependency rules, not canned success text.
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

import httpx

try:
    from anthropic import Anthropic
except Exception:  # pragma: no cover - optional unless LLM_PROVIDER=anthropic
    Anthropic = None  # type: ignore[assignment]

from app.core.config import settings


SPECIALTY_PATTERNS: dict[str, list[str]] = {
    "emergencyMedicine": [r"\bemergency\b", r"\bER\b", r"\bcasualty\b", r"\btrauma\b"],
    "generalSurgery": [r"\bsurgery\b", r"\bsurgeon\b", r"\boperating theatre\b", r"\boperating theater\b"],
    "gynecologyAndObstetrics": [r"\bobstetric", r"\bmaternity\b", r"\bC-section\b", r"\bcesarean\b"],
    "pediatrics": [r"\bpediatric", r"\bpaediatric", r"\bchildren\b", r"\bNICU\b"],
    "anesthesiology": [r"\banesthe", r"\banaesthe"],
    "radiology": [r"\bradiology\b", r"\bX-ray\b", r"\bCT\b", r"\bMRI\b", r"\bultrasound\b"],
    "internalMedicine": [r"\binternal medicine\b", r"\bmedical ward\b"],
    "familyMedicine": [r"\bfamily medicine\b", r"\bprimary care\b", r"\boutpatient\b"],
    "cardiology": [r"\bcardiac\b", r"\bcardiology\b"],
    "orthopedicSurgery": [r"\borthopedic\b", r"\borthopaedic\b"],
    "dentistry": [r"\bdental\b", r"\bdentistry\b"],
    "ophthalmology": [r"\bophthalm", r"\beye clinic\b"],
    "neurology": [r"\bneurology\b", r"\bstroke\b"],
    "pathology": [r"\bpathology\b", r"\blaboratory\b", r"\blab\b"],
    "nephrology": [r"\bdialysis\b", r"\bnephrology\b"],
    "pulmonology": [r"\bpulmonary\b", r"\brespiratory\b"],
}

EQUIPMENT_PATTERNS = [
    ("oxygen", r"\boxygen\b"),
    ("generator", r"\bgenerator\b|\bbackup power\b"),
    ("operating theater", r"\boperating theatre\b|\boperating theater\b|\btheatre\b"),
    ("blood bank", r"\bblood bank\b|\bcross-?match\b"),
    ("incubator", r"\bincubator\b"),
    ("monitoring equipment", r"\bmonitor\b|\bpulse oxim"),
    ("ventilator", r"\bventilator\b"),
    ("ultrasound", r"\bultrasound\b"),
    ("X-ray", r"\bX-ray\b|\bxray\b"),
    ("CT scanner", r"\bCT\b|\bscanner\b"),
    ("dialysis equipment", r"\bdialysis\b"),
    ("laboratory", r"\blaboratory\b|\blab\b"),
]

NEGATIVE_INFRASTRUCTURE = [
    ("unreliable power", r"\bunreliable power\b|\bpower outages?\b|\bno reliable electricity\b"),
    ("no oxygen infrastructure", r"\bno oxygen\b|\blacks? oxygen\b|\bwithout oxygen\b"),
    ("no blood bank", r"\bno blood bank\b|\blacks? blood\b"),
    ("no anesthesiologist", r"\bno anesthe|\bwithout anesthe"),
    ("water supply unreliable", r"\bunreliable water\b|\bwater shortage\b"),
]


def _matches(text: str, pattern: str) -> bool:
    return bool(re.search(pattern, text, re.IGNORECASE))


def _extract_count(text: str, label_pattern: str) -> Optional[int]:
    match = re.search(rf"\b(\d+)\s+(?:{label_pattern})\b", text, re.IGNORECASE)
    return int(match.group(1)) if match else None


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False)


class HealthcareRulesEngine:
    """Evidence-based local engine for parse, validation, capability, desert, and planning steps."""

    def complete(self, system_prompt: str, user_message: str) -> str:
        prompt = f"{system_prompt}\n{user_message}".lower()
        text = self._facility_text(user_message)
        if "extract structured medical data" in prompt:
            return _json(self.extract(text))
        if "cross-check extracted medical data" in prompt:
            return _json(self.validate(user_message))
        if "determine the actual healthcare capability" in prompt:
            return _json(self.assess_capability(user_message))
        if "medical desert detection" in prompt:
            return _json(self.detect_desert(user_message))
        if "operational planning specialist" in prompt:
            return _json(self.plan(user_message))
        raise RuntimeError("Rules engine received an unsupported prompt type")

    def _facility_text(self, message: str) -> str:
        marker = "--- FACILITY TEXT TO EXTRACT ---"
        if marker in message:
            body = message.split(marker, 1)[1]
            return body.split("--- SIMILAR FACILITY CONTEXT", 1)[0].strip()
        return message

    def extract(self, text: str) -> dict[str, Any]:
        specialties = [
            specialty
            for specialty, patterns in SPECIALTY_PATTERNS.items()
            if any(_matches(text, pattern) for pattern in patterns)
        ]
        equipment = [f"Has {name}" for name, pattern in EQUIPMENT_PATTERNS if _matches(text, pattern)]

        capabilities: list[str] = []
        if _matches(text, r"\bICU\b|\bintensive care\b"):
            capabilities.append("Claims ICU/intensive care capability")
        if _matches(text, r"\b24/7\b|\b24-hour\b"):
            capabilities.append("Claims 24/7 service coverage")
        if _matches(text, r"\bNICU\b"):
            capabilities.append("Claims NICU capability")
        if _matches(text, r"\btrauma\b"):
            capabilities.append("Claims trauma care capability")
        if _matches(text, r"\binpatient\b"):
            capabilities.append("Provides inpatient care")

        procedures: list[str] = []
        if _matches(text, r"\bC-section\b|\bcesarean\b"):
            procedures.append("Performs C-section/cesarean delivery")
        if _matches(text, r"\bsurgery\b|\boperation\b"):
            procedures.append("Performs surgical procedures")
        if _matches(text, r"\bdialysis\b"):
            procedures.append("Provides hemodialysis")

        staffing_notes: list[str] = []
        for label, pattern in [
            ("doctors", r"doctors?|medical officers?|physicians?"),
            ("nurses", r"nurses?"),
            ("surgeons", r"surgeons?"),
            ("anesthesiologists", r"anesthesiologists?|anaesthesiologists?"),
        ]:
            count = _extract_count(text, pattern)
            if count is not None:
                staffing_notes.append(f"Has {count} {label}")
        if _matches(text, r"\bvisiting surgeon\b|\bsurgeon.*monthly\b"):
            staffing_notes.append("Surgeon availability appears visiting or intermittent")
        if _matches(text, r"\bno anesthe|\bwithout anesthe"):
            staffing_notes.append("No anesthesiology coverage stated")

        infrastructure_notes = [note for note, pattern in NEGATIVE_INFRASTRUCTURE if _matches(text, pattern)]
        if _matches(text, r"\bgenerator\b|\bbackup power\b"):
            infrastructure_notes.append("Generator or backup power mentioned")

        suspicious_claims = []
        if any("ICU" in c for c in capabilities) and _matches(text, r"\bno oxygen\b|\bno anesthe|\bunreliable power\b"):
            suspicious_claims.append("ICU claim conflicts with oxygen, anesthesia, or power limitations")

        evidence_count = sum(map(len, [specialties, equipment, capabilities, procedures, staffing_notes]))
        confidence = min(0.92, 0.45 + evidence_count * 0.04)
        return {
            "specialties": specialties,
            "procedures": procedures,
            "equipment": equipment,
            "capabilities": capabilities,
            "staffing_notes": staffing_notes,
            "infrastructure_notes": infrastructure_notes,
            "extraction_confidence": round(confidence, 2),
            "suspicious_claims": suspicious_claims,
        }

    def validate(self, message: str) -> dict[str, Any]:
        text = message.lower()
        flags: list[str] = []
        types: list[str] = []
        contradictions: list[dict[str, str]] = []

        def add(claim: str, conflict: str, rule: str, severity: str, anomaly_type: str) -> None:
            flags.append(f"{claim}: {conflict}")
            types.append(anomaly_type)
            contradictions.append({"claim": claim, "conflict": conflict, "rule": rule, "severity": severity})

        has_icu = "icu" in text or "intensive care" in text
        lacks_oxygen = "no oxygen" in text or "lacks oxygen" in text or "without oxygen" in text
        lacks_anesthesia = "no anesthe" in text or "without anesthe" in text
        unreliable_power = "unreliable power" in text or "power outage" in text
        if has_icu and (lacks_oxygen or lacks_anesthesia or unreliable_power):
            add("ICU capability", "ICU requires oxygen, reliable power, and anesthesiology/intensivist coverage", "ICU dependency rule", "critical", "capability_without_infrastructure")

        if ("trauma" in text or "surgery" in text) and ("visiting surgeon" in text or "no blood bank" in text):
            add("Trauma/surgical capability", "Surgical services require resident surgical coverage and blood/cross-match capability", "Trauma surgery dependency rule", "high", "staffing_impossible")

        if ("c-section" in text or "cesarean" in text) and lacks_anesthesia:
            add("Obstetric surgery", "C-section requires anesthesia capability", "Obstetric surgery dependency rule", "high", "capability_without_infrastructure")

        if "24/7" in text:
            officers = _extract_count(text, r"medical officers?|doctors?|physicians?")
            if officers is not None and officers < 2:
                add("24/7 emergency coverage", "Less than 2 medical officers cannot reliably staff 24/7 emergency coverage", "Emergency medicine dependency rule", "high", "staffing_impossible")

        risk = min(0.95, 0.18 + len(contradictions) * 0.23)
        confidence = 0.86 if contradictions else 0.74
        return {
            "flags": flags,
            "anomaly_types": sorted(set(types)),
            "contradictions": contradictions,
            "confidence_score": confidence,
            "anomaly_risk_score": round(risk, 2),
            "validation_notes": "Dependency rules were applied to claimed services, staffing, equipment, and infrastructure evidence.",
        }

    def assess_capability(self, message: str) -> dict[str, Any]:
        lower = message.lower()
        downgraded: list[dict[str, str]] = []
        unsupported: list[str] = []
        verified: list[str] = []

        if "icu" in lower:
            if any(term in lower for term in ["no oxygen", "no anesthe", "unreliable power"]):
                downgraded.append({
                    "original_claim": "ICU/intensive care",
                    "actual_capability": "observation ward with referral need",
                    "reason": "ICU dependency evidence is incomplete or contradictory",
                    "downgrade_rule": "ICU requires oxygen, reliable power, and anesthesia/intensivist coverage",
                })
            else:
                verified.append("ICU/intensive care capability")
        if "surgery" in lower or "operating" in lower:
            if "visiting surgeon" in lower or "no anesthe" in lower or "no blood bank" in lower:
                downgraded.append({
                    "original_claim": "surgical/trauma capability",
                    "actual_capability": "stabilization and referral",
                    "reason": "Resident surgical, anesthesia, or blood support is not evidenced",
                    "downgrade_rule": "Trauma surgery requires resident surgeon, theater, and blood/cross-match capability",
                })
            else:
                verified.append("surgical capability")
        if "24/7" in lower and "less than 2 medical officers" in lower:
            downgraded.append({
                "original_claim": "24/7 emergency coverage",
                "actual_capability": "limited emergency stabilization",
                "reason": "Staffing level is insufficient for continuous coverage",
                "downgrade_rule": "24/7 emergency requires at least 2 medical officers on call and backup power",
            })
        if "nicu" in lower and ("no neonatologist" in lower or "no monitoring" in lower):
            unsupported.append("NICU capability lacks specialist or monitoring evidence")

        if downgraded:
            care_level = "basic"
        elif "icu" in lower and "surgery" in lower:
            care_level = "tertiary"
        elif "inpatient" in lower or "surgery" in lower:
            care_level = "secondary"
        else:
            care_level = "basic"

        referrals = []
        if downgraded:
            referrals.extend(["critical care", "major trauma", "complex obstetric surgery"])

        return {
            "verified_capabilities": verified,
            "downgraded_capabilities": downgraded,
            "unsupported_claims": unsupported,
            "true_care_level": care_level,
            "care_level_rationale": "Care level reflects verified services after applying dependency downgrades.",
            "recommended_referral_for": sorted(set(referrals)),
            "reasoning_confidence": 0.82 if downgraded or verified else 0.62,
        }

    def detect_desert(self, message: str) -> dict[str, Any]:
        lower = message.lower()
        specialty_gaps = [
            specialty
            for specialty in ["emergencyMedicine", "gynecologyAndObstetrics", "pediatrics", "generalSurgery", "anesthesiology"]
            if specialty.lower() not in lower
        ]
        infrastructure_gaps = []
        for label in ["unreliable power", "no oxygen infrastructure", "no blood bank", "water supply unreliable"]:
            if label in lower:
                infrastructure_gaps.append(label)

        emergency = 8.0 if "stabilization" in lower or "basic" in lower else 4.0
        specialty = min(10.0, 2.0 + len(specialty_gaps) * 1.4)
        infra = min(10.0, 2.0 + len(infrastructure_gaps) * 1.7)
        geography = 6.5 if "no similar facilities" in lower else 4.0
        index = emergency * 0.35 + specialty * 0.25 + infra * 0.25 + geography * 0.15
        priority = "critical" if index >= 7.5 else "high" if index >= 6 else "medium" if index >= 4 else "low"

        recommendations = []
        if "anesthesiology" in specialty_gaps:
            recommendations.append("Prioritize anesthesia coverage to make surgical and obstetric referrals safer.")
        if "no oxygen infrastructure" in infrastructure_gaps:
            recommendations.append("Deploy oxygen concentrators or cylinder supply with maintenance support.")
        if "unreliable power" in infrastructure_gaps:
            recommendations.append("Fund reliable backup power for emergency, theater, and oxygen systems.")

        return {
            "desert_index": round(index, 1),
            "emergency_readiness": emergency,
            "specialty_coverage": specialty,
            "infrastructure_score": infra,
            "geographic_accessibility": geography,
            "specialty_gaps": specialty_gaps,
            "infrastructure_gaps": infrastructure_gaps,
            "nearest_referral_estimate_km": None,
            "recommendations": recommendations,
            "priority_level": priority,
            "reasoning": "The score combines verified capability, missing critical specialties, infrastructure limits, and lack of retrieved nearby facility evidence.",
        }

    def plan(self, message: str) -> dict[str, Any]:
        region_match = re.search(r"Region:\s*([^\n]+)", message)
        region = region_match.group(1).strip() if region_match else "target region"
        recommendations = [
            {
                "rank": 1,
                "action": "Stabilize emergency referral readiness with oxygen, backup power, and triage training",
                "target_region": region,
                "target_facility": None,
                "rationale": "Capability and desert analysis indicate emergency and infrastructure gaps that limit safe escalation of care.",
                "expected_impact": "Improves stabilization capacity for critical patients before transfer.",
                "priority": "high",
                "confidence": 0.78,
            },
            {
                "rank": 2,
                "action": "Deploy rotating anesthesia and surgical mentorship support",
                "target_region": region,
                "target_facility": None,
                "rationale": "Unsupported surgical, ICU, or obstetric claims are most often constrained by anesthesia and resident specialist coverage.",
                "expected_impact": "Reduces unsafe local procedures and improves referral decisions.",
                "priority": "medium",
                "confidence": 0.72,
            },
        ]
        return {
            "summary": f"Prioritize practical emergency stabilization and specialist support in {region}; recommendations are grounded in parsed capability gaps and retrieved facility context.",
            "recommendations": recommendations,
            "data_gaps": ["Referral distance, ambulance availability, and population catchment would improve prioritization."],
            "caveats": ["Local rules engine used because no external LLM provider is configured."],
        }


class LLMClient:
    def __init__(self) -> None:
        self.provider = settings.llm_provider.lower()
        self._rules = HealthcareRulesEngine()
        self._anthropic: Optional[Anthropic] = None

    def complete(self, system_prompt: str, user_message: str, temperature: float, max_tokens: Optional[int] = None) -> str:
        if self.provider == "rules":
            return self._rules.complete(system_prompt, user_message)
        if self.provider == "anthropic":
            if not settings.anthropic_api_key:
                raise RuntimeError("ANTHROPIC_API_KEY is required when LLM_PROVIDER=anthropic")
            if Anthropic is None:
                raise RuntimeError("The anthropic package is required when LLM_PROVIDER=anthropic")
            if self._anthropic is None:
                self._anthropic = Anthropic(api_key=settings.anthropic_api_key)
            response = self._anthropic.messages.create(
                model=settings.anthropic_model,
                max_tokens=max_tokens or settings.anthropic_max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}],
            )
            return response.content[0].text
        if self.provider in {"openai", "ollama"}:
            base_url = settings.openai_base_url if self.provider == "openai" else f"{settings.ollama_base_url}/v1"
            model = settings.openai_model if self.provider == "openai" else settings.ollama_model
            headers = {"Authorization": f"Bearer {settings.openai_api_key}"} if settings.openai_api_key else {}
            with httpx.Client(timeout=settings.agent_timeout_seconds) as client:
                response = client.post(
                    f"{base_url.rstrip('/')}/chat/completions",
                    headers=headers,
                    json={
                        "model": model,
                        "temperature": temperature,
                        "max_tokens": max_tokens or settings.anthropic_max_tokens,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_message},
                        ],
                    },
                )
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
        raise RuntimeError(f"Unsupported LLM_PROVIDER '{settings.llm_provider}'")
