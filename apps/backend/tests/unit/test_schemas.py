"""Unit tests for Pydantic schema validation."""
import pytest
from pydantic import ValidationError
from app.schemas.facility import IDPRequest, FacilityCreate, NGOQueryRequest


def test_idp_request_valid():
    req = IDPRequest(
        raw_text="Hospital with ICU and 200 beds in Northern Ghana.",
        facility_name="Test Hospital",
        region="Northern",
    )
    assert req.raw_text
    assert req.save_result is True  # default


def test_idp_request_too_short():
    with pytest.raises(ValidationError):
        IDPRequest(raw_text="short")


def test_facility_create_defaults():
    fc = FacilityCreate(name="Test", facility_type="hospital")
    assert fc.address_country == "Ghana"
    assert fc.address_country_code == "GH"


def test_ngo_query_request():
    req = NGOQueryRequest(query="Where should mobile units deploy?")
    assert req.include_citations is True
    assert req.max_recommendations == 5
