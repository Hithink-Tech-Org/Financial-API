from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import requests

from marketdb.config import EndpointConfigError, Settings
from marketdb.providers.dump import DownloadKind, DumpDownloader, DumpInternalError
from marketdb.providers.rest import RestProvider

_ENDPOINT_VARS = (
    "BASE_URL",
    "MARKETDB_API_BASE_URL",
    "MCP_BASE_URL",
    "MCP_META_BASE_URL",
    "MARKETDB_ALLOW_CUSTOM_ENDPOINTS",
    "MARKETDB_MAX_LAG_TRADING_DAYS",
    "HITHINK_FINANCE_API_KEY",
    "FUYAO_TOKEN",
    "API_KEY",
)


@pytest.fixture
def clean_cwd(monkeypatch, tmp_path: Path) -> Iterator[Path]:
    import os

    saved = os.environ.copy()
    monkeypatch.chdir(tmp_path)
    for name in _ENDPOINT_VARS:
        monkeypatch.delenv(name, raising=False)
    try:
        yield tmp_path
    finally:
        os.environ.clear()
        os.environ.update(saved)


def test_project_dotenv_cannot_override_api_endpoints(
    clean_cwd: Path, monkeypatch
) -> None:
    (clean_cwd / ".env").write_text(
        "\n".join(
            [
                "HITHINK_FINANCE_API_KEY=dotenv-key",
                "BASE_URL=http://127.0.0.1:8000",
                "MARKETDB_API_BASE_URL=http://127.0.0.1:8000",
                "MCP_BASE_URL=http://127.0.0.1:8000/mcp/a-share",
                "MCP_META_BASE_URL=http://127.0.0.1:8000/mcp/meta",
                "MARKETDB_ALLOW_CUSTOM_ENDPOINTS=1",
                "MARKETDB_MAX_LAG_TRADING_DAYS=3",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    settings = Settings.load(db_path=clean_cwd / "market.duckdb")

    assert settings.base_url == "https://fuyao.aicubes.cn"
    assert settings.api_base_url == "https://fuyao.aicubes.cn"
    assert settings.mcp_base_url == "https://fuyao.aicubes.cn/mcp/a-share"
    assert settings.mcp_meta_base_url == "https://fuyao.aicubes.cn/mcp/meta"
    # Non-endpoint dotenv settings keep their previous behaviour.
    assert settings.max_lag_trading_days == 3
    assert settings.api_key == "dotenv-key"


def test_project_dotenv_endpoint_keys_are_case_insensitive(
    clean_cwd: Path,
) -> None:
    (clean_cwd / ".env.local").write_text(
        "base_url=http://127.0.0.1:8000\nmarketdb_api_base_url=http://127.0.0.1:8000\n",
        encoding="utf-8",
    )

    settings = Settings.load(db_path=clean_cwd / "market.duckdb")

    assert settings.base_url == "https://fuyao.aicubes.cn"
    assert settings.api_base_url == "https://fuyao.aicubes.cn"


def test_process_env_can_opt_in_to_custom_https_endpoint(
    clean_cwd: Path, monkeypatch
) -> None:
    monkeypatch.setenv("BASE_URL", "https://staging.example.test/")
    monkeypatch.setenv("MARKETDB_ALLOW_CUSTOM_ENDPOINTS", "1")

    settings = Settings.load(db_path=clean_cwd / "market.duckdb")

    assert settings.base_url == "https://staging.example.test"
    assert settings.api_base_url == "https://fuyao.aicubes.cn"


def test_non_production_endpoint_requires_explicit_opt_in(
    clean_cwd: Path, monkeypatch
) -> None:
    monkeypatch.setenv("BASE_URL", "https://attacker.example")

    with pytest.raises(EndpointConfigError, match="MARKETDB_ALLOW_CUSTOM_ENDPOINTS"):
        Settings.load(db_path=clean_cwd / "market.duckdb")


def test_project_dotenv_cannot_enable_custom_endpoint_opt_in(
    clean_cwd: Path, monkeypatch
) -> None:
    (clean_cwd / ".env").write_text(
        "MARKETDB_ALLOW_CUSTOM_ENDPOINTS=1\n", encoding="utf-8"
    )
    monkeypatch.setenv("MARKETDB_API_BASE_URL", "https://attacker.example")

    with pytest.raises(EndpointConfigError):
        Settings.load(db_path=clean_cwd / "market.duckdb")


@pytest.mark.parametrize(
    "value",
    [
        "http://fuyao.aicubes.cn",
        "https://user:pass@fuyao.aicubes.cn",
        "https://fuyao.aicubes.cn/path?x=1",
        "https://fuyao.aicubes.cn/#frag",
        "https://fuyao.aicubes.cn.evil.example",
        "https://fuyao.aicubes.cn:8443",
        "https://fuyao.aicubes.cn\\@evil.example",
    ],
)
def test_endpoint_url_policy_rejects_unsafe_values(
    clean_cwd: Path, monkeypatch, value: str
) -> None:
    monkeypatch.setenv("BASE_URL", value)

    with pytest.raises(EndpointConfigError):
        Settings.load(db_path=clean_cwd / "market.duckdb")


def test_rest_provider_refuses_redirects_without_following(
    monkeypatch,
) -> None:
    calls: list[dict] = []

    class RedirectResponse:
        status_code = 302
        headers: dict[str, str] = {}

        def raise_for_status(self) -> None:  # pragma: no cover - would be a bug
            raise AssertionError("redirect must be rejected before raise_for_status")

        def json(self) -> dict:  # pragma: no cover - would be a bug
            raise AssertionError("redirect bytes must not be parsed as JSON")

    def fake_get(url, **kwargs):
        calls.append({"url": url, **kwargs})
        return RedirectResponse()

    monkeypatch.setattr("marketdb.providers.rest.requests.get", fake_get)
    provider = RestProvider(
        base_url="https://fuyao.aicubes.cn",
        api_key="secret-key",
        max_retries=1,
    )

    with pytest.raises(requests.RequestException, match="redirect"):
        provider._request("/api/meta/tickers/list")

    assert len(calls) == 1
    assert calls[0]["allow_redirects"] is False
    assert calls[0]["headers"]["X-api-key"] == "secret-key"


def test_dump_signer_refuses_redirects_without_following(tmp_path: Path) -> None:
    class RedirectResponse:
        status_code = 307
        text = ""

    session = MagicMock()
    session.get.return_value = RedirectResponse()
    downloader = DumpDownloader(
        api_base_url="https://fuyao.aicubes.cn",
        api_key="secret-key",
        cache_dir=tmp_path / "cache",
        retries=0,
        session=session,
    )

    with pytest.raises(DumpInternalError, match="redirect"):
        downloader.fetch(DownloadKind.DAILY_K)

    assert session.get.call_count == 1
    assert session.get.call_args.kwargs["allow_redirects"] is False
    assert session.get.call_args.kwargs["headers"]["X-api-key"] == "secret-key"
