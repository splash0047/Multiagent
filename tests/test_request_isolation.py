import asyncio
import os
import sys
from types import SimpleNamespace

import pytest

from src.utils.request_context import get_openai_api_key, research_credentials
from src.utils.llm_router import LLMCallRecord, get_tracker, reset_tracker, _build_cloud_llm


def test_concurrent_credentials_and_usage_survive_worker_handoffs(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'server-test-key')

    async def run(key):
        with research_credentials(key):
            reset_tracker()
            await asyncio.sleep(0)
            observed = await asyncio.to_thread(get_openai_api_key)
            get_tracker().log_call(LLMCallRecord(key, 'reasoning', 'mock', 'openai', 1))
            await asyncio.sleep(0)
            assert [r.agent for r in get_tracker().records] == [key]
            assert get_tracker().summary()['cloud_calls'] == 1
            assert os.environ['OPENAI_API_KEY'] == 'server-test-key'
            return observed

    async def concurrent():
        return await asyncio.gather(run('request-a'), run('request-b'))

    assert asyncio.run(concurrent()) == ['request-a', 'request-b']
    assert get_openai_api_key() == 'server-test-key'


def test_credentials_restore_after_failure_and_nested_context(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'server-test-key')
    with research_credentials('outer'):
        with pytest.raises(RuntimeError):
            with research_credentials('inner'):
                raise RuntimeError('test failure')
        assert get_openai_api_key() == 'outer'
    assert get_openai_api_key() == 'server-test-key'


def test_router_passes_request_key_explicitly(monkeypatch):
    calls = []
    monkeypatch.setitem(sys.modules, 'langchain_openai', SimpleNamespace(ChatOpenAI=lambda **kwargs: calls.append(kwargs) or object()))
    monkeypatch.setenv('OPENAI_API_KEY', 'server-test-key')
    with research_credentials('request-test-key'):
        _, model, provider = _build_cloud_llm('unused', 0)
    assert calls[0]['api_key'] == 'request-test-key'
    assert provider == 'openai'
    assert os.environ['OPENAI_API_KEY'] == 'server-test-key'
