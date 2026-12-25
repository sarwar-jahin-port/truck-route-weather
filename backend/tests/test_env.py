import pytest
from django.core.exceptions import ImproperlyConfigured

from config.env import env_bool, env_int, env_list, env_required, env_url


@pytest.mark.parametrize(("raw", "expected"), [("true", True), (" ON ", True), ("0", False)])
def test_env_bool_reads_common_spellings(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: bool
) -> None:
    monkeypatch.setenv("FLAG", raw)

    assert env_bool("FLAG") is expected


def test_env_bool_rejects_unclear_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FLAG", "ture")

    with pytest.raises(ImproperlyConfigured, match="FLAG"):
        env_bool("FLAG")


def test_env_list_ignores_blanks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOSTS", "a.example, ,b.example,")

    assert env_list("HOSTS") == ["a.example", "b.example"]


def test_env_required_fails_when_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KEY", " ")

    with pytest.raises(ImproperlyConfigured, match="KEY"):
        env_required("KEY")


def test_env_int_has_a_default_and_rejects_words(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COUNT", "")
    assert env_int("COUNT", default=2) == 2

    monkeypatch.setenv("COUNT", "two")
    with pytest.raises(ImproperlyConfigured, match="COUNT"):
        env_int("COUNT", default=2)


def test_env_url_needs_a_scheme(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADDRESS", "https://api.example/")
    assert env_url("ADDRESS", default="") == "https://api.example"

    monkeypatch.setenv("ADDRESS", "api.example")
    with pytest.raises(ImproperlyConfigured, match="ADDRESS"):
        env_url("ADDRESS", default="")
