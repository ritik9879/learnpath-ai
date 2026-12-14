import pytest

from utils import ValidationError, is_safe_link, redact, safe_endpoint, validate_request


def test_valid_goal():  # requirement 1
    r = validate_request("  I want to learn Python basics in 5 days ", "Beginner", 5, 2, "Mixed")
    assert r.goal == "I want to learn Python basics in 5 days" and r.days == 5


@pytest.mark.parametrize("goal", ["", "   ", None, "ab", "x" * 301])
def test_invalid_goal(goal):  # requirement 2
    with pytest.raises(ValidationError):
        validate_request(goal)


@pytest.mark.parametrize("days", [0, -3, 61, "abc", None, 2.5, True])
def test_invalid_duration(days):  # requirement 3
    with pytest.raises(ValidationError):
        validate_request("Learn SQL", days=days)


@pytest.mark.parametrize("hours", [0, -1, 13, "x"])
def test_invalid_hours(hours):
    with pytest.raises(ValidationError):
        validate_request("Learn SQL", daily_hours=hours)


def test_requires_a_source_and_known_level():
    with pytest.raises(ValidationError):
        validate_request("Learn SQL", resource_types=[])
    with pytest.raises(ValidationError):
        validate_request("Learn SQL", level="Wizard")


def test_redact_removes_credentials():
    s = redact("failed key=AIzaSyA1234567890123456789012345 url https://h.example/mcp/path?token=abc123 ck_abcdefgh12345")
    assert "AIzaSy" not in s and "abc123" not in s and "ck_abcdefgh" not in s


def test_safe_endpoint_hides_path():
    assert safe_endpoint("https://mcp.example.com/secret/token?x=1") == "https://mcp.example.com/…"


def test_only_http_links_are_clickable():
    assert is_safe_link("https://a.com/x") and not is_safe_link("javascript:alert(1)") and not is_safe_link("")
