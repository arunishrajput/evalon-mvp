# ADR-002: PostgreSQL + pgvector as the database

**Status:** Accepted

## Context

Evalon needs two genuinely different kinds of storage: relational data with real referential integrity (users, hackathons, criteria, submissions, evaluations, rankings — all of it transactional, all of it queried with joins and aggregates for the admin dashboard) and vector data for RAG retrieval (repo-content embeddings the mentor chatbot searches against). The candidates considered were PostgreSQL with the `pgvector` extension, MongoDB, and a standalone vector database (Qdrant). Full comparison in `RESEARCH.md`.

## Decision

Use **PostgreSQL 16** via the `pgvector/pgvector:pg16` image (not `postgres:16-alpine`, which lacks the extension) for everything — relational tables and the `repo_embeddings.embedding VECTOR(768)` column alike, with an HNSW index (`vector_cosine_ops`) for similarity search.

## Consequences

**Positive:**
- One datastore, one transaction. A submission and its embeddings can be created, updated, or deleted together with real atomicity — no dual-write problem, no "the submission was deleted but its vectors weren't" cleanup job to write and monitor.
- Full SQL is available for exactly the queries this product needs a lot of: rank windows, score-bucket histograms, percentile calculations, per-hackathon aggregation for the admin dashboard. These are native SQL operations, not an aggregation-pipeline DSL to learn.
- One connection pool, one set of credentials, one backup story, one thing to run in Docker Compose.
- HNSW cosine similarity search on `pgvector` is proven sufficient at this build's actual scale (tens of embedded chunks per submission, a handful of hackathons) — verified live with real 768-dimensional vectors from `nomic-embed-text`.

**Negative:**
- `pgvector`'s ANN performance and tuning surface is genuinely behind a purpose-built vector database like Qdrant at large scale — millions of vectors, aggressive recall/latency tradeoffs, quantization options. This build never approaches that scale, but a future SaaS version with many large hackathons and full-codebase embedding (not just curated code samples) would eventually hit this ceiling.
- Standard `pgvector` (not the newer `pgvectorscale` extensions) doesn't support some of the more advanced index types available in dedicated vector stores.
- Combining two very different access patterns (OLTP relational writes and ANN vector search) on one instance means they compete for the same cache and I/O budget — invisible at this build's scale, a real capacity-planning question at production scale.
