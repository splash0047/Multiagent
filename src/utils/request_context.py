"""Credentials scoped to one research run, including its worker threads."""
from contextlib import contextmanager
from contextvars import ContextVar
import os

_openai_key: ContextVar[str | None] = ContextVar('openai_key', default=None)


def get_openai_api_key() -> str | None:
    return _openai_key.get() or os.environ.get('OPENAI_API_KEY')


@contextmanager
def research_credentials(api_key: str | None):
    token = _openai_key.set(api_key)
    try:
        yield
    finally:
        _openai_key.reset(token)
