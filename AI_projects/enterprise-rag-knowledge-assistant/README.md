# Enterprise RAG Knowledge Assistant

A retrieval-augmented generation system that answers questions **only from approved enterprise
documents**, with role-based access control enforced *before* retrieval, human approval gates for
sensitive actions, full audit logging, and a quantitative evaluation harness.

Runs fully offline with zero installed dependencies (`python scripts/run_demo.py`) using a
deterministic local embedder and an extractive "stub" generator, and swaps to real Anthropic
Claude generation with one environment variable when an API key is available.

## Why it's built this way

Enterprise RAG systems fail in specific, predictable ways: the model answers from outside the
approved corpus (hallucination), a low-privilege user sees content their role shouldn't grant them
(access control), and nobody can reconstruct *why* the system said what it said after the fact
(no audit trail). This project addresses each directly rather than bolting them on:

- **Grounding is structural, not a prompt request.** The model is only ever shown the retrieved
  chunks it's explicitly given, tagged `[S1]`, `[S2]`, ... — see `src/generation/prompt_builder.py`.
  Every claim in an answer must cite a tag; a question with no supporting source gets an explicit
  "I don't have enough approved context" response instead of a guess (`src/generation/llm_client.py`).
- **RBAC filters *before* retrieval, not after.** `src/retrieval/retriever.py` passes the caller's
  allowed classification tiers into the vector search itself (`src/access_control/rbac.py`), so
  restricted content is never a retrieval candidate for a role that shouldn't see it — it can't leak
  through a prompt-engineering failure because it's never in the prompt.
- **Sensitive actions require a second human**, regardless of role. Any query whose best-matching
  source is `restricted`, plus a fixed set of actions (export, delete, policy changes), is queued in
  `src/access_control/approval.py` instead of answered inline. This "step-up" gate applies even to
  Admin — least standing privilege over blanket trust in a role.
- **Every step is audited.** `src/audit/logger.py` appends one JSON line per query, retrieval,
  generation, and approval decision — replayable, exportable to a SIEM, and never mutated in place.
- **Evaluation is a first-class part of the system**, not an afterthought — see below.

## Architecture

```
Documents (.md/.txt, front-matter classification)
        │
        ▼
  Ingestion & Chunking  (src/ingestion)        paragraph-aware sliding window,
        │                                       configurable size/overlap
        ▼
  Embedding             (src/embeddings)       pluggable backend behind one interface
        │
        ▼
  Vector Store           (src/retrieval)        cosine similarity + persistence
        │
        ▼
  Retriever  ◄──────────  RBAC filter           role → allowed classification tiers
        │                 (src/access_control)
        ▼
  Prompt Builder          (src/generation)      numbered sources, citation contract
        │
        ▼
  Approval Gate  ────────► Approval Queue        sensitive actions / restricted content
        │  (if clear)      (src/access_control)  require human sign-off before generation
        ▼
  LLM Client               (src/generation)      stub (offline) | Anthropic Claude
        │
        ▼
  Answer + Source Attribution + Audit Log Entry
```

Every arrow above is a real module boundary — `src/api/main.py` is the only place they're wired
together, so any layer (e.g. swapping the vector store for FAISS/pgvector, or the embedder for a
real model) can change without touching the others.

## Quick start

```bash
# Zero dependencies — pure standard library
python scripts/run_demo.py     # end-to-end walkthrough across 4 roles
python scripts/run_eval.py     # runs the labeled eval set, prints metrics

# Optional: run tests
pip install pytest
python -m pytest tests/ -v

# Optional: run the real API (RBAC/approval/audit all live, still offline generation by default)
pip install -r requirements.txt
uvicorn src.api.main:app --reload
```

To enable real generation via Claude instead of the offline extractive stub:

```bash
cp .env.example .env
# set RAG_LLM_PROVIDER=anthropic and ANTHROPIC_API_KEY=sk-ant-...
```

### Demo walkthrough (`scripts/run_demo.py`)

Ingests a 4-document sample corpus (PTO policy: internal, incident runbook: internal, data
classification policy: confidential, executive compensation bands: restricted) and runs 8 scenarios:
a grounded, cited answer; an RBAC denial (employee can't see confidential content, so the model
correctly has nothing on-topic to cite); a manager whose access still stops below restricted; the
step-up approval gate firing even for Admin on restricted content; a second Admin approving it;
the same query succeeding post-approval; and a hallucination guardrail on a question the corpus
simply doesn't cover.

## Evaluation

`src/evaluation/metrics.py` implements the five criteria this project targets:

| Metric | What it measures | Method |
|---|---|---|
| **Relevance** | Does the answer address the question's key terms? | Token overlap (query ∩ answer); pluggable LLM-judge callable for production |
| **Groundedness** | Is the answer's content traceable to retrieved sources? | Token overlap (answer ∩ union of source texts), citation markers excluded |
| **Hallucination risk** | Inverse of groundedness, penalized further for uncited claims | `1 - groundedness`, +0.25 if no `[S#]` tag is present |
| **Retrieval quality** | Precision/recall/F1 of retrieved chunk IDs vs. a labeled expected set | Set comparison against `data/eval/eval_dataset.json` |
| **Latency** | End-to-end wall-clock time per query | Measured around retrieve→generate in `QueryEngine.ask` |

`scripts/run_eval.py` runs `data/eval/eval_dataset.json` (7 labeled questions, including one with
no correct source — a deliberate "should refuse" case) and writes a full report to
`data/eval/last_report.json`.

**Two honest caveats, by design of the offline demo:**
1. The eval harness runs as a `MANAGER` principal by default. The VP-compensation question in the
   eval set is scored against a `restricted`-tier chunk that a Manager's role can never retrieve —
   it deliberately scores `retrieval_f1: 0.0`, which is *correct RBAC behavior*, not a retrieval bug.
   Retrieval-quality numbers must always be read alongside the access-control model, not as a
   context-free leaderboard score.
2. The offline stub LLM is *extractive* — it builds answers directly from retrieved sentences, so
   groundedness scores near 1.0 almost by construction. Groundedness/hallucination-risk become
   discriminating once a real generative model is in the loop (`RAG_LLM_PROVIDER=anthropic`), since
   a real model can paraphrase or drift from its sources in ways an extractive stub cannot.

## Project layout

```
src/
  ingestion/        document loaders (.md/.txt + front-matter classification), chunking
  embeddings/        pluggable embedder interface (local hashing-trick | HTTP endpoint)
  retrieval/          vector store + RBAC-aware retriever with lexical re-rank
  generation/          prompt construction, LLM client (stub | Anthropic), orchestration
  access_control/       RBAC (roles → classification tiers) + human approval queue
  audit/               append-only structured JSONL audit log
  evaluation/          relevance / groundedness / hallucination / retrieval-quality metrics
  api/                 FastAPI surface: /ingest /query /approvals /audit
data/
  sample_docs/         4 sample enterprise documents with classification front-matter
  eval/                labeled eval set + generated report
scripts/
  run_demo.py           end-to-end offline walkthrough
  run_eval.py            evaluation harness runner
tests/                  21 unit tests: chunking, RBAC/approval, retrieval, metrics
```

## What a production deployment would change

- Swap `LocalHashEmbedder` for a real embedding model, and `VectorStore`'s brute-force cosine scan
  for FAISS/pgvector/OpenSearch — both are isolated behind their current interfaces.
- Back `ApprovalQueue` and `AuditLogger` with a real database instead of in-memory/JSONL, and notify
  approvers (Slack/email) instead of requiring a poll.
- Add an LLM-judge implementation for `relevance_score`/`groundedness_score` (both already accept an
  optional judge callable) for higher-fidelity, non-lexical scoring.
