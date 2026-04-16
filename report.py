"""
Report Generator

Formats the scored recommendations into a readable terminal report
using the `rich` library, with an option to export as plain text.
"""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box
from rich.text import Text

console = Console()


def _medal(rank: int) -> str:
    return {1: "🥇", 2: "🥈", 3: "🥉"}.get(rank, f"#{rank}")


def generate_report(result: dict, export_txt: str | None = None) -> None:
    """
    Print a formatted report to the terminal.
    Optionally write plain text to `export_txt` path.
    """
    reqs    = result["requirements"]
    recs    = result["scored_recommendations"]
    synth   = result.get("claude_synthesis", {})
    weights = result.get("scoring_weights", {})

    lines: list[str] = []

    def p(text: str = "") -> None:
        lines.append(text)
        console.print(text)

    # ── Header ───────────────────────────────────────────────────────────────
    console.print(Panel(
        f"[bold cyan]Ireland Manufacturing Site Selection Report[/bold cyan]\n"
        f"[white]{reqs['manufacturing_type'].title()}  |  "
        f"{reqs['land_area_acres']} acres  |  "
        f"{reqs['workforce_size']:,} employees  |  "
        f"Logistics: {reqs['logistics_intensity']}[/white]",
        box=box.DOUBLE_EDGE,
    ))
    lines.append("=" * 70)
    lines.append("IRELAND MANUFACTURING SITE SELECTION REPORT")
    lines.append(f"Type: {reqs['manufacturing_type']}  |  "
                 f"Land: {reqs['land_area_acres']} acres  |  "
                 f"Staff: {reqs['workforce_size']:,}  |  "
                 f"Logistics: {reqs['logistics_intensity']}")
    lines.append("=" * 70)

    # ── Scoring Weights ──────────────────────────────────────────────────────
    if weights:
        weight_table = Table(title="Scoring Weights Applied", box=box.SIMPLE)
        weight_table.add_column("Factor", style="cyan")
        weight_table.add_column("Weight", style="bold yellow", justify="right")

        factors = [
            ("Land Availability", "land"),
            ("IDA Incentives", "incentive"),
            ("Labour Market", "labour"),
            ("Logistics", "logistics"),
            ("EPA Complexity", "epa"),
            ("Energy Costs", "energy"),
        ]

        weight_lines = ["\nSCORING WEIGHTS (Parsed from your query)"]

        for label, key in factors:
            w = weights.get(key, 0)
            pct = f"{w*100:.0f}%"
            weight_table.add_row(label, pct)
            weight_lines.append(f"  {label:<20} {pct:>6}")

        console.print(weight_table)
        lines.extend(weight_lines)

    # ── Executive Summary ────────────────────────────────────────────────────
    summary = synth.get("summary", "")
    if summary:
        console.print(Panel(summary, title="Executive Summary", border_style="green"))
        lines.append(f"\nEXECUTIVE SUMMARY\n{summary}\n")

    # ── Score Table ──────────────────────────────────────────────────────────
    table = Table(title="County Scorecard", box=box.SIMPLE_HEAVY, show_lines=True)
    table.add_column("Rank",      style="bold", justify="center")
    table.add_column("County",    style="cyan")
    table.add_column("Site",      style="white")
    table.add_column("Composite", style="bold yellow", justify="right")
    table.add_column("Land",      justify="right")
    table.add_column("Incentive", justify="right")
    table.add_column("Labour",    justify="right")
    table.add_column("Logistics", justify="right")
    table.add_column("EPA",       justify="right")
    table.add_column("Energy",    justify="right")

    score_lines = [
        f"\n{'Rank':<6} {'County':<12} {'Composite':>10} "
        f"{'Land':>6} {'Incentv':>8} {'Labour':>7} "
        f"{'Logstcs':>8} {'EPA':>5} {'Energy':>7}",
        "-" * 72,
    ]

    for rec in recs:
        bd = rec["breakdown"]
        table.add_row(
            _medal(rec["rank"]),
            rec["county"],
            rec["site_name"][:30],
            f"{rec['composite_score']:.1f}",
            f"{bd['land_score']:.0f}",
            f"{bd['incentive_score']:.0f}",
            f"{bd['labour_score']:.0f}",
            f"{bd['logistics_score']:.0f}",
            f"{bd['epa_score']:.0f}",
            f"{bd['energy_score']:.0f}",
        )
        score_lines.append(
            f"  #{rec['rank']:<4} {rec['county']:<12} {rec['composite_score']:>10.1f} "
            f"{bd['land_score']:>6.0f} {bd['incentive_score']:>8.0f} {bd['labour_score']:>7.0f} "
            f"{bd['logistics_score']:>8.0f} {bd['epa_score']:>5.0f} {bd['energy_score']:>7.0f}"
        )

    console.print(table)
    lines.extend(score_lines)

    # ── Per-county detail ────────────────────────────────────────────────────
    for rec in recs[:3]:
        tool_data = result.get("tool_data", {})
        county    = rec["county"]

        # Pull per-county data snippets
        labour_row = next(
            (r for r in tool_data.get("fetch_labour_market", {}).get("results", [])
             if r["county"] == county), {}
        )
        logistics_row = next(
            (r for r in tool_data.get("fetch_logistics", {}).get("results", [])
             if r["county"] == county), {}
        )
        ida_row = next(
            (r for r in tool_data.get("fetch_ida_incentives", {}).get("results", [])
             if r["county"] == county), {}
        )
        epa_row = next(
            (r for r in tool_data.get("fetch_epa_permits", {}).get("results", [])
             if r["county"] == county), {}
        )
        energy_row = next(
            (r for r in tool_data.get("fetch_energy_costs", {}).get("results", [])
             if r["county"] == county), {}
        )

        detail_lines = [
            f"Site:           {rec['site_name']} ({rec['available_acres']} acres available)",
            f"IDA grant:      Tier {ida_row.get('tier','?')}  —  {ida_row.get('regional_aid_rate_pct','?')}% Regional Aid",
            f"Labour pool:    {labour_row.get('manufacturing_workforce_pool', '?'):,} manufacturing workers",
            f"Unemployment:   {labour_row.get('unemployment_rate_pct','?')}%  |  Avg wage: €{labour_row.get('avg_industrial_wage_eur','?'):,}/yr",
            f"Port:           {logistics_row.get('nearest_port','?')} ({logistics_row.get('port_km','?')} km)",
            f"Motorway:       {logistics_row.get('nearest_motorway','?')} ({logistics_row.get('motorway_km','?')} km)",
            f"EPA complexity: {epa_row.get('permit_complexity','?')}  |  Est. {epa_row.get('estimated_permit_months','?')} months",
            f"Electricity:    {energy_row.get('industrial_electricity_cent_per_kwh','?')} c/kWh  |  Grid risk: {energy_row.get('grid_connection_risk','?')}",
        ]

        if rec.get("key_strengths"):
            detail_lines.append("Strengths:      " + "; ".join(rec["key_strengths"]))
        if rec.get("key_risks"):
            detail_lines.append("Risks:          " + "; ".join(rec["key_risks"]))
        if rec.get("recommended_next_steps"):
            detail_lines.append("Next steps:     " + "; ".join(rec["recommended_next_steps"]))

        detail_text = "\n".join(detail_lines)

        console.print(Panel(
            detail_text,
            title=f"[bold]{_medal(rec['rank'])} #{rec['rank']}: {county} — Score {rec['composite_score']:.1f}/100[/bold]",
            border_style="cyan" if rec["rank"] == 1 else "white",
        ))
        lines.append(f"\n{_medal(rec['rank'])} #{rec['rank']}: {county}  (Score: {rec['composite_score']:.1f}/100)")
        lines.extend(f"  {ln}" for ln in detail_lines)

    # ── Export ───────────────────────────────────────────────────────────────
    if export_txt:
        with open(export_txt, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        console.print(f"\n[green]Report saved to {export_txt}[/green]")
