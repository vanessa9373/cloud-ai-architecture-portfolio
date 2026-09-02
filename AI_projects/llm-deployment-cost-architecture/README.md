# LLM Deployment and Cost Architecture

A parameterized cost model comparing a **managed LLM API** against **self-hosting an open-weight
model**, for an estimated 500,000 monthly requests. Every dollar in the comparison traces back to a
named, documented assumption in code — this is a transparent estimator meant to make a build-vs-buy
tradeoff legible and reproducible, not a vendor quote.

## The question

At what point does self-hosting an LLM start making financial sense over a managed API, and what
does that comparison actually have to account for beyond raw compute? This project evaluates one
concrete scenario end-to-end: **500,000 requests/month**, covering inference, compute, storage,
engineering support, monitoring, scaling headroom, and operational risk on both sides.

## Result

```
$ python scripts/generate_report.py

Scenario: 500,000 requests/month (6,000,000/year), avg 300 input / 300 output tokens per request.

Managed API
  inference input tokens:  $1,440.00
  inference output tokens: $7,200.00
  Total: $8,640.00/year ($0.001440/request)

Self-Hosted
  gpu compute:        $17,625.12
  engineering mlops:  $49,000.00
  storage:             $1,200.00
  monitoring:          $2,400.00
  contingency:         $3,511.26
  Total: $73,736.38/year ($0.012289/request)

Recommendation: Managed API is ~8.5x cheaper (~$65,100/year difference) at this volume.
```

**Recommendation: managed API.** At 500K requests/month, self-hosting costs roughly 8-9x more —
and that's before accounting for the slower time-to-production and the ongoing support burden of
owning inference infrastructure (see below). Full generated output lives in
`output/cost_comparison_report.md` and `output/cost_comparison.csv`.

## Assumptions, made explicit (`src/scenarios.py`)

**Workload:** 500,000 requests/month, ~300 input + ~300 output tokens per request — a typical
assistant-style chat turn including some retrieved context.

**Managed API** — usage-based pricing only, no infrastructure line items, because that's the actual
value proposition:
| Line item | Assumption |
|---|---|
| Input tokens | $0.80 / 1M tokens |
| Output tokens | $4.00 / 1M tokens |
| Support/integration overhead | $0 — no dedicated on-call needed at this volume |

**Self-hosted** — an open-weight model served on owned GPU infrastructure:
| Line item | Assumption |
|---|---|
| GPU compute | 2x always-on GPU instances (active + standby for HA) at $1.006/hr each |
| Engineering (MLOps) | 0.35 FTE of a $140,000 fully-loaded engineer — capacity planning, upgrades, on-call, patching |
| Storage | $1,200/year — model weights, vector index, logs |
| Monitoring | $2,400/year — observability/alerting stack |
| Contingency | 5% buffer for security/compliance/incident response |

Change any of these in `src/scenarios.py` and re-run the report — the model recomputes everything
downstream, including the recommendation and cost multiple.

## Why managed wins here, beyond the dollar total

The dollar comparison already favors managed by ~8.5x, but the full evaluation considered:

- **Delivery speed.** Managed API integration is an API key and a client library; self-hosting is
  provisioning GPUs, building a serving stack, and validating latency/throughput under load before
  shipping anything.
- **Scalability.** A traffic spike on a managed API is the provider's capacity problem. Self-hosted
  capacity is a human decision made ahead of time — under-provision and you get latency/errors,
  over-provision and the "self-hosted is cheaper" argument gets weaker fast.
- **Operational risk.** Self-hosting means owning model upgrades, security patching, GPU driver
  compatibility, and incident response for a service that, if it goes down, takes the product's core
  feature with it. That risk is exactly what the 0.35 FTE engineering line item is pricing in — and
  it's a floor, not a ceiling.
- **Where self-hosting *does* start to win:** at high enough sustained volume the usage-based
  managed cost eventually crosses the largely-fixed self-hosted cost. Run
  `python scripts/breakeven.py` to see the crossover point under these assumptions (~4.3M
  requests/month, ~8.5x this scenario's volume). **Caveat:** the self-hosted model holds GPU
  instance count fixed at 2 regardless of volume — it doesn't model needing more capacity at 4M+
  requests/month, so the real breakeven point is higher than this number suggests. Treat it as a
  lower bound, not a precise crossover.

## Quick start

```bash
python scripts/generate_report.py    # regenerate output/cost_comparison_report.md + .csv
python scripts/breakeven.py          # find the monthly-request volume where self-hosting wins

pip install pytest
python -m pytest tests/ -v           # 6 tests covering the cost math
```

## Project layout

```
src/
  cost_model.py    WorkloadProfile, ManagedApiAssumptions, SelfHostedAssumptions,
                     estimate_managed_api_cost, estimate_self_hosted_cost, compare
  scenarios.py       the 500K/month scenario's documented assumptions
  report.py          renders a Comparison to markdown / CSV
scripts/
  generate_report.py  runs the scenario, writes output/
  breakeven.py         binary-searches for the volume where self-hosting becomes cheaper
output/               generated report + CSV (committed so the result is visible without running code)
tests/                 cost-math unit tests
```
