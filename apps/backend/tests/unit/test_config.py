from app.core.config import Settings


def test_default_settings():
    s = Settings()
    assert s.api_v1_prefix == "/api/v1"
    assert s.rag_top_k == 5


def test_cors_origins_parsed_from_string():
    s = Settings(cors_origins='["http://localhost:3000"]')
    assert isinstance(s.cors_origins, list)


def test_is_production_flag():
    s = Settings(app_env="production")
    assert s.is_production is True


def test_is_development_flag():
    s = Settings(app_env="development")
    assert s.is_development is True
