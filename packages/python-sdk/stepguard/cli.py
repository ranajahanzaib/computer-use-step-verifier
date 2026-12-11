"""StepGuard local operations CLI."""

from __future__ import annotations

import json
import os
from pathlib import Path

import typer
import uvicorn
from rich import print

from .engine import evaluate
from .models import Policy, PolicySimulation

app = typer.Typer(no_args_is_help=True, help="Verify computer-use actions before execution.")
policy_app = typer.Typer(no_args_is_help=True, help="Validate and simulate local policies.")
app.add_typer(policy_app, name="policy")


@app.command()
def serve(host: str = "127.0.0.1", port: int = 3000) -> None:
    """Start the local verification gateway and dashboard."""
    uvicorn.run("stepguard.api:app", host=host, port=port, app_dir="packages/python-sdk")


@app.command()
def doctor() -> None:
    """Check local configuration and data directory."""
    db = os.getenv("STEPGUARD_DB", ".stepguard/stepguard.db")
    version = __import__("sys").version.split()[0]
    print(f"[bold green]StepGuard ready[/bold green] · Python {version} · DB {db}")
    print("Execution adapter: [yellow]not configured (fail-closed)[/yellow]")


@app.command()
def demo(host: str = "127.0.0.1", port: int = 3000) -> None:
    """Start the local dashboard in clearly labeled demonstration mode."""
    os.environ["STEPGUARD_MODE"] = "demo"
    uvicorn.run("stepguard.api:app", host=host, port=port, app_dir="packages/python-sdk")


@app.command()
def verify_chain() -> None:
    """Check local evidence ledger integrity."""
    from .store import Ledger

    ledger = Ledger()
    valid = ledger.verify_chain()
    print(json.dumps({"valid": valid, "events": len(ledger.events(500))}, indent=2))
    if not valid:
        raise typer.Exit(1)


@policy_app.command("validate")
def validate_policy(path: Path) -> None:
    """Validate a JSON policy schema without activating it."""
    try:
        policy = Policy.model_validate_json(path.read_text())
    except Exception as exc:
        print(f"[bold red]Invalid policy:[/bold red] {exc}")
        raise typer.Exit(2) from exc
    print(json.dumps({"valid": True, "id": policy.id, "version": policy.version}, indent=2))


@policy_app.command("simulate")
def simulate_policy(path: Path) -> None:
    """Evaluate a recorded proposal using a supplied policy simulation JSON file."""
    try:
        simulation = PolicySimulation.model_validate_json(path.read_text())
        decision = evaluate(
            simulation.proposal,
            simulation.observation,
            simulation.goal,
            policy=simulation.policy,
        ).decision
    except Exception as exc:
        print(f"[bold red]Simulation input invalid:[/bold red] {exc}")
        raise typer.Exit(2) from exc
    print(json.dumps(decision.model_dump(mode="json"), indent=2))
