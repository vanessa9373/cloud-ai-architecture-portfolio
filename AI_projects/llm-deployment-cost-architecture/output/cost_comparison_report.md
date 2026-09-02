# LLM Deployment Cost Comparison

Scenario: **500,000 requests/month** (6,000,000/year), avg 300 input / 300 output tokens per request.

## Managed API

- inference input tokens: $1,440.00
- inference output tokens: $7,200.00
- **Total: $8,640.00/year** ($0.001440/request)

## Self-Hosted

- gpu compute: $17,625.12
- engineering mlops: $49,000.00
- storage: $1,200.00
- monitoring: $2,400.00
- contingency: $3,511.26
- **Total: $73,736.38/year** ($0.012289/request)

## Recommendation

**Managed API** is approximately **8.53x** cheaper ($65,096.38/year difference) at this volume.

Cost alone doesn't decide it — see the README for the full evaluation across cost, delivery speed, scalability, and operational/support burden.
