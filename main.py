"""
Ireland Manufacturing Site Selection Agent
==========================================

Usage:
  python main.py
  python main.py --query "We're building a pharma plant, need 15 acres, 300 employees..."
  python main.py --export report.txt

Environment:
  ANTHROPIC_API_KEY=sk-ant-...   (or set in .env file)
"""

from __future__ import annotations

import argparse
import sys

from dotenv import load_dotenv
from rich.console import Console
from rich.prompt import Prompt

from agent import run_agent
from report import generate_report

load_dotenv()
console = Console()

DEFAULT_QUERY = (
    "We're building a manufacturing plant, need 10 acres, 200 employees, "
    "heavy logistics needs, western Ireland preferred"
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ireland Site Selection Agent")
    parser.add_argument(
        "--query", "-q",
        type=str,
        default=None,
        help="Site requirements in natural language",
    )
    parser.add_argument(
        "--export", "-e",
        type=str,
        default=None,
        help="Export report to this text file path",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress verbose agent output",
    )
    args = parser.parse_args()

    # Prompt interactively if no query supplied
    if args.query:
        query = args.query
    else:
        console.print(
            "\n[bold cyan]Ireland Manufacturing Site Selection Agent[/bold cyan]\n"
            "Describe your requirements in plain English.\n"
            f"[dim]Example: {DEFAULT_QUERY}[/dim]\n"
        )
        query = Prompt.ask("[bold]Your requirements[/bold]", default=DEFAULT_QUERY)

    if not query.strip():
        console.print("[red]No query provided. Exiting.[/red]")
        sys.exit(1)

    console.print(f"\n[dim]Query: {query}[/dim]\n")

    try:
        result = run_agent(query, verbose=not args.quiet)
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted.[/yellow]")
        sys.exit(0)
    except Exception as exc:
        console.print(f"\n[red]Agent error: {exc}[/red]")
        raise

    generate_report(result, export_txt=args.export)


if __name__ == "__main__":
    main()
