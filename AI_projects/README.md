# AI / LLM Systems Projects

Three self-contained, working projects covering the parts of production LLM systems that are
usually described in a slide deck rather than actually built: grounded retrieval with access
control, the build-vs-buy cost tradeoff, and the evaluation/support loop that catches regressions
before customers do.

Each project runs offline with zero installed dependencies — clone and run the scripts named below,
no API keys required. Each also has a real, optional path to a live Anthropic Claude model behind
a one-line provider switch.

## [`enterprise-rag-knowledge-assistant/`](./enterprise-rag-knowledge-assistant)

A RAG system that answers only from approved enterprise documents, with role-based access control
enforced *before* retrieval (not as post-hoc redaction), human approval gates for sensitive/restricted
content, full audit logging, and source-attributed answers. Includes an evaluation harness scoring
relevance, groundedness, hallucination risk, latency, and retrieval quality.

```bash
cd enterprise-rag-knowledge-assistant && python scripts/run_demo.py
```

## [`llm-deployment-cost-architecture/`](./llm-deployment-cost-architecture)

A parameterized cost model comparing a managed LLM API against self-hosting an open-weight model at
500,000 requests/month — every dollar traces to a named, editable assumption in code. Managed API
comes out ~8.5x cheaper at this volume (~$8,600/yr vs. ~$73,700/yr); includes a breakeven-volume
finder for where that flips.

```bash
cd llm-deployment-cost-architecture && python scripts/generate_report.py
```

## [`llm-quality-safety-support-framework/`](./llm-quality-safety-support-framework)

An 11-case test scenario suite across five failure categories (ambiguous prompts, missing context,
unsupported claims, unsafe actions, retrieval failures), six evaluation metrics, and a support
workflow (detect → triage → escalate → root cause → mitigate → resolve → feedback loop) wired
directly to the eval metrics via threshold-based monitoring — a regressed model run automatically
opens real incidents.

```bash
cd llm-quality-safety-support-framework && python scripts/run_evaluation.py
```

## Running everything

```bash
for d in enterprise-rag-knowledge-assistant llm-deployment-cost-architecture llm-quality-safety-support-framework; do
  echo "=== $d ==="
  (cd "$d" && python3 -m pytest tests/ -q)
done
```
