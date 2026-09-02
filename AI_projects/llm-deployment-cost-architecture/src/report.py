"""Renders a Comparison into a markdown report and a CSV line-item table."""
from __future__ import annotations

import csv
import io

from .cost_model import Comparison


def to_markdown(comparison: Comparison) -> str:
    w = comparison.workload
    m, s = comparison.managed, comparison.self_hosted

    lines: list[str] = []
    lines.append("# LLM Deployment Cost Comparison")
    lines.append("")
    lines.append(
        f"Scenario: **{w.monthly_requests:,} requests/month** "
        f"({w.annual_requests:,}/year), avg {w.avg_input_tokens} input / "
        f"{w.avg_output_tokens} output tokens per request."
    )
    lines.append("")
    lines.append("## Managed API")
    lines.append("")
    for name, value in m.line_items.items():
        lines.append(f"- {name.replace('_', ' ')}: ${value:,.2f}")
    lines.append(f"- **Total: ${m.total:,.2f}/year** (${m.per_request(w.annual_requests):.6f}/request)")
    lines.append("")
    lines.append("## Self-Hosted")
    lines.append("")
    for name, value in s.line_items.items():
        lines.append(f"- {name.replace('_', ' ')}: ${value:,.2f}")
    lines.append(f"- **Total: ${s.total:,.2f}/year** (${s.per_request(w.annual_requests):.6f}/request)")
    lines.append("")
    lines.append("## Recommendation")
    lines.append("")
    lines.append(
        f"**{comparison.cheaper}** is approximately **{comparison.cost_multiple}x** cheaper "
        f"(${comparison.savings:,.2f}/year difference) at this volume."
    )
    lines.append("")
    lines.append(
        "Cost alone doesn't decide it — see the README for the full evaluation across cost, "
        "delivery speed, scalability, and operational/support burden."
    )
    return "\n".join(lines) + "\n"


def to_csv(comparison: Comparison) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["option", "line_item", "annual_cost_usd"])
    for name, value in comparison.managed.line_items.items():
        writer.writerow(["Managed API", name, f"{value:.2f}"])
    writer.writerow(["Managed API", "TOTAL", f"{comparison.managed.total:.2f}"])
    for name, value in comparison.self_hosted.line_items.items():
        writer.writerow(["Self-Hosted", name, f"{value:.2f}"])
    writer.writerow(["Self-Hosted", "TOTAL", f"{comparison.self_hosted.total:.2f}"])
    return buf.getvalue()
