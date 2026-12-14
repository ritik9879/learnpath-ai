from config import DEFAULT_GEMINI_MODEL, Settings, load_settings, mask


def test_defaults_when_env_empty():
    s = load_settings(env={}, load_dotenv_file=False)
    assert s.gemini_api_key == "" and s.gemini_model == DEFAULT_GEMINI_MODEL
    assert s.configured_servers() == []


def test_reads_env_and_timeout():
    s = load_settings(env={"GEMINI_API_KEY": " k ", "GEMINI_MODEL": "m1", "YOUTUBE_MCP_URL": "https://x/y", "MCP_TIMEOUT_SECONDS": "7"},
                      load_dotenv_file=False)
    assert s.gemini_api_key == "k" and s.gemini_model == "m1" and s.mcp_timeout == 7.0
    assert s.configured_servers() == ["youtube"]


def test_bad_timeout_falls_back():
    assert load_settings(env={"MCP_TIMEOUT_SECONDS": "abc"}, load_dotenv_file=False).mcp_timeout == 30.0


def test_overrides_ignore_blank():
    s = load_settings(env={"GEMINI_API_KEY": "envkey"}, load_dotenv_file=False)
    assert s.with_overrides(gemini_api_key="").gemini_api_key == "envkey"
    assert s.with_overrides(gemini_api_key="ui").gemini_api_key == "ui"


def test_repr_and_mask_never_leak_secrets():
    s = Settings(gemini_api_key="AIzaSySECRETSECRETSECRET123", composio_api_key="ck_supersecretvalue")
    text = repr(s)
    assert "SECRETSECRET" not in text and "supersecret" not in text
    assert "SECRET" not in mask("AIzaSySECRETSECRETSECRET123")
