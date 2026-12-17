from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

from .credentials import resolve_api_key

_DEFAULT_ENV_FILES = (".env", ".env.local")

# API endpoint variables are deliberately not loaded from a project-local
# dotenv file: a malicious working directory could otherwise redirect requests
# carrying the user's API key to an attacker-controlled server. Only the
# process environment (an explicit user action) may override the endpoints.
_ENDPOINT_ENV_VARS = frozenset(
    {
        "BASE_URL",
        "MARKETDB_API_BASE_URL",
        "MCP_BASE_URL",
        "MCP_META_BASE_URL",
    }
)
_ALLOW_CUSTOM_ENDPOINTS_ENV = "MARKETDB_ALLOW_CUSTOM_ENDPOINTS"
_DOTENV_BLOCKLIST = _ENDPOINT_ENV_VARS | {_ALLOW_CUSTOM_ENDPOINTS_ENV}
_DEFAULT_API_ORIGIN = "https://fuyao.aicubes.cn"


class EndpointConfigError(ValueError):
    """Raised when an API endpoint override fails the URL/origin policy."""


def _load_dotenv_once() -> None:
    for name in _DEFAULT_ENV_FILES:
        path = Path.cwd() / name
        if not path.is_file():
            continue
        for key, value in dotenv_values(path).items():
            if value is None or key.strip().upper() in _DOTENV_BLOCKLIST:
                continue
            os.environ.setdefault(key, value)


def _custom_endpoints_allowed() -> bool:
    return os.getenv(_ALLOW_CUSTOM_ENDPOINTS_ENV, "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _endpoint_from_env(name: str, default: str) -> str:
    raw = os.getenv(name, default)
    value = raw.strip().rstrip("/")
    if not value:
        raise EndpointConfigError(f"{name} must not be empty")
    if any(ch.isspace() for ch in value) or "\\" in value:
        raise EndpointConfigError(f"{name} is not a valid URL")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise EndpointConfigError(f"{name} is not a valid URL") from exc
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise EndpointConfigError(
            f"{name} must be a plain https:// URL without credentials, query or fragment"
        )
    host = parsed.hostname.lower()
    origin = f"https://{host}" if port in (None, 443) else f"https://{host}:{port}"
    if origin != _DEFAULT_API_ORIGIN and not _custom_endpoints_allowed():
        raise EndpointConfigError(
            f"{name} origin {origin!r} is not allowed; only {_DEFAULT_API_ORIGIN} "
            f"is trusted. Set {_ALLOW_CUSTOM_ENDPOINTS_ENV}=1 in the process "
            "environment to opt in to a custom https endpoint."
        )
    return value


@dataclass(frozen=True)
class Settings:
    api_key: str | None
    base_url: str
    mcp_base_url: str
    mcp_meta_base_url: str
    db_path: Path
    data_root: Path
    max_lag_trading_days: int
    rest_min_interval_seconds: float
    # Dump (Parquet) download channel — see docs/api-market-dumps-download-url.md.
    api_base_url: str
    dump_cache_dir: Path
    dump_keep_cache: bool
    dump_download_retries: int

    @classmethod
    def load(
        cls,
        *,
        db_path: str | os.PathLike[str] | None = None,
        data_root: str | os.PathLike[str] | None = None,
    ) -> "Settings":
        _load_dotenv_once()
        resolved_db = Path(
            db_path
            or os.getenv("MARKETDB_DB_PATH")
            or "./data/market.duckdb"
        ).expanduser()
        resolved_data_root = Path(
            data_root
            or os.getenv("MARKETDB_DATA_ROOT")
            or "./refer-to/data"
        ).expanduser()
        cache_override = os.getenv("MARKETDB_DUMP_CACHE_DIR")
        # Cache lives under the project data root (./data/.cache/dumps by default)
        # so it stays close to the DB and is easy to clean.
        resolved_cache = (
            Path(cache_override).expanduser()
            if cache_override
            else resolved_db.parent / ".cache" / "dumps"
        )
        return cls(
            api_key=resolve_api_key(),
            base_url=_endpoint_from_env("BASE_URL", "https://fuyao.aicubes.cn"),
            mcp_base_url=_endpoint_from_env(
                "MCP_BASE_URL", "https://fuyao.aicubes.cn/mcp/a-share"
            ),
            mcp_meta_base_url=_endpoint_from_env(
                "MCP_META_BASE_URL", "https://fuyao.aicubes.cn/mcp/meta"
            ),
            db_path=resolved_db,
            data_root=resolved_data_root,
            max_lag_trading_days=int(os.getenv("MARKETDB_MAX_LAG_TRADING_DAYS", "7")),
            rest_min_interval_seconds=float(
                os.getenv("MARKETDB_REST_MIN_INTERVAL_SECONDS", "0.2")
            ),
            api_base_url=_endpoint_from_env(
                "MARKETDB_API_BASE_URL", "https://fuyao.aicubes.cn"
            ),
            dump_cache_dir=resolved_cache,
            dump_keep_cache=os.getenv("MARKETDB_DUMP_KEEP_CACHE", "0") not in ("", "0", "false", "False"),
            dump_download_retries=int(os.getenv("MARKETDB_DUMP_DOWNLOAD_RETRIES", "1")),
        )
