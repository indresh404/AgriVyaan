"""Supabase client wrapper.

The backend uses the SECRET (service role) key only, server-side. This bypasses RLS.
Never expose this client or key to clients.
"""
from __future__ import annotations

from typing import Any, Optional

from supabase import Client, create_client

from app.config import get_settings

_client: Optional[Client] = None


class DatabaseNotConfiguredError(RuntimeError):
    pass


def get_supabase() -> Client:
    global _client
    if _client is None:
        settings = get_settings()
        url = (settings.supabase_url or "").strip()
        key = (settings.supabase_secret_key or "").strip()
        if not url or "placeholder" in url.lower() or not key or "placeholder" in key.lower() or "replace-with-real" in key.lower():
            raise DatabaseNotConfiguredError(
                "Database is not configured. Add real SUPABASE_URL and SUPABASE_SECRET_KEY in backend/.env, then run backend/migrations/001_schema.sql in Supabase."
            )
        _client = create_client(url, key)
    return _client


def set_supabase(client: Optional[Client]) -> None:
    """For tests: inject a fake client."""
    global _client
    _client = client


class DB:
    """Convenience accessor. Use DB().table('users')..."""

    def table(self, name: str):
        return get_supabase().table(name)

    def storage(self):
        return get_supabase().storage

    def rpc(self, fn: str, params: dict[str, Any] | None = None):
        return get_supabase().rpc(fn, params or {})
