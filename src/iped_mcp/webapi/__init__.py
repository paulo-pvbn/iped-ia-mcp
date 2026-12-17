"""Acesso às Web APIs do IPED: cliente HTTP, registro de fontes e cache de texto."""

from iped_mcp.webapi.cache import TextCache
from iped_mcp.webapi.errors import (
    DuplicateSource,
    ItemUnavailable,
    QueryRejected,
    ServerUnreachable,
    UnknownSource,
    WebApiError,
)
from iped_mcp.webapi.http import WebApi, safe_filename
from iped_mcp.webapi.registry import ConfigError, Registry, endpoints_from_env

__all__ = [
    "ConfigError",
    "DuplicateSource",
    "ItemUnavailable",
    "QueryRejected",
    "Registry",
    "ServerUnreachable",
    "TextCache",
    "UnknownSource",
    "WebApi",
    "WebApiError",
    "endpoints_from_env",
    "safe_filename",
]
