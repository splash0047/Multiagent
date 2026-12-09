# Portfolio reliability review — 9 December 2026

## Changes
- Replace per-request mutation/deletion of `OPENAI_API_KEY` with context-scoped credentials passed directly to the OpenAI client.
- Isolate usage trackers between research runs, including concurrent SSE streams and worker-thread calls; include OpenAI calls in cloud counts.
- Validate nonblank bounded queries, hide credentials in schema representations, and avoid returning provider exception details to clients.
- Add the missing `langchain-openai` dependency, fix the clone/setup directory, and replace unsupported “hallucination-free” claims.
- Add an isolated, pinned offline test environment and CI workflow.

## Validation
Fresh Python 3.12 environment using `requirements-test.txt`:
`python -m pytest tests -q` — **5 passed**. Tests cover simultaneous HTTP streams,
worker handoffs, failure cleanup, server-key preservation, query validation and
sanitized error events. The graph and external services are mocked.

## Portfolio wording and remaining work
“Built a LangGraph research prototype with specialized planning, search,
validation and synthesis stages, FastAPI SSE output and optional vector memory.”
CrewAI is not used by the inspected source. Live evidence-quality benchmarks,
provider integration tests, authentication, document tenancy, upload limits and
real token-based cost accounting remain work. Current cost figures are rough
estimates, not verified billing savings. The test dependency file does not
replace the production dependency manifest.
