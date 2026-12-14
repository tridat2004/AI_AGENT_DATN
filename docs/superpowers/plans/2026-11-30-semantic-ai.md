# Embedding and project retrieval implementation plan

Goal: semantic assignee matching and retrieval-augmented project drafts across the existing three repositories.
Architecture: Nest authorizes and supplies bounded current data; FastAPI embeds content with the Google Gen AI SDK, caches only hash/vector pairs in local SQLite, computes cosine similarity and sends the top project references to Gemini generation. No separate vector database.
Decisions: RAG corpus is existing project descriptions and task titles, not arbitrary uploaded documents. Only accessible, nondeleted projects are candidates. Archived accessible projects may be useful examples. Cache is not a searchable global corpus and never expands access.
- [ ] Agent: bounded embeddings, content/model cache, validation, timeout and fallback; tests for caching/model changes/invalid vectors.
- [ ] Recommendation: profile bio/capacity plus current-project completed history, semantic weight with explainable breakdown, explicit rules fallback; test ordering/zero evidence.
- [ ] Draft retrieval: bounded accessible projects from Nest, top three semantic references, server-generated citations, no invented source IDs; test authorization and unavailable/no-match cases.
- [ ] Frontend: reference toggle and sources, semantic/fallback indication without changing explicit confirmation.
- [ ] Verification: unit/integration/browser checks, build, final review and configuration notes.

Weights (initial heuristic, not validated accuracy): .40 skill + .30 semantic + .15 workload + .10 completed history + .05 continuity.
Fallback keeps existing rules-v2 weights. Weekly capacity scales workload slots (40h = 10 open tasks), explicitly approximate because tasks lack reliable estimates.
Cache: model+content hash, 30 day TTL, maximum 10000 vectors; no raw source text; provider calls limited to batches, total deadline. Content edits naturally miss the cache.
