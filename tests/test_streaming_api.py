"""HTTP contract tests with an offline graph; no external model calls."""
import asyncio
import importlib
import json
import sys
from types import ModuleType, SimpleNamespace

import httpx
import pytest

from src.utils.request_context import get_openai_api_key
from src.utils.llm_router import get_tracker, LLMCallRecord


@pytest.fixture
def api(monkeypatch):
    async def stream(state):
        key = await asyncio.to_thread(get_openai_api_key)
        await asyncio.sleep(0)
        get_tracker().log_call(LLMCallRecord(state['query'], 'reasoning', 'mock', 'openai', 1))
        yield {'planner': {'query': state['query'], 'test_key': key}}

    graph = SimpleNamespace(astream=stream)
    stubs = {
        'src.orchestrator.pipeline': {'build_pipeline': lambda: SimpleNamespace(compile=lambda: graph)},
        'src.agents.ingestion': {'ingest_document': lambda *args: {}},
        'src.tools.document_parser': {'SUPPORTED_EXTENSIONS': {'.txt'}},
    }
    for name, attrs in stubs.items():
        module = ModuleType(name)
        module.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.delitem(sys.modules, 'src.api', raising=False)
    module = importlib.import_module('src.api')
    yield module
    sys.modules.pop('src.api', None)


@pytest.mark.asyncio
async def test_simultaneous_streams_use_separate_credentials_and_counts(api, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'server-test-key')
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api.app), base_url='http://test') as client:
        responses = await asyncio.gather(*[
            client.post('/api/research', json={'query': key, 'openai_api_key': key})
            for key in ['caller-a', 'caller-b']
        ])
        for response, key in zip(responses, ['caller-a', 'caller-b']):
            assert response.status_code == 200
            events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith('data: ')]
            assert events[0]['state_update']['test_key'] == key
            assert events[-1]['model_usage_log']['total_llm_calls'] == 1
        response = await client.post('/api/research', json={'query': 'server fallback'})
        assert 'server-test-key' in response.text
    assert get_openai_api_key() == 'server-test-key'


@pytest.mark.asyncio
async def test_invalid_queries_rejected_and_stream_errors_are_sanitized(api):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api.app), base_url='http://test') as client:
        for query in ['', '   ', 'x' * 10001]:
            assert (await client.post('/api/research', json={'query': query})).status_code == 422

        async def failing_stream(state):
            raise RuntimeError('provider response containing a private key')
            yield

        api.pipeline_app.astream = failing_stream
        response = await client.post('/api/research', json={'query': 'test'})
        assert 'Research failed.' in response.text
        assert 'private key' not in response.text
        assert 'completed' not in response.text
