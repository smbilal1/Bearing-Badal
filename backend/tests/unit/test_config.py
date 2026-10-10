from tests.conftest import make_settings


def test_cors_origins_from_comma_separated_string() -> None:
    settings = make_settings(cors_origins="http://localhost:3000, https://admin.example.com")
    assert settings.cors_origins == ["http://localhost:3000", "https://admin.example.com"]


def test_empty_cors_origins() -> None:
    assert make_settings(cors_origins="").cors_origins == []


def test_secrets_are_not_in_repr() -> None:
    settings = make_settings(database_url="postgresql+asyncpg://u:hunter2@host/db")
    assert "hunter2" not in repr(settings)
    assert "hunter2" not in str(settings.model_dump())


def test_empty_test_database_url_means_unset() -> None:
    assert make_settings(test_database_url="").test_database_url is None
