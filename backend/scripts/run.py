"""RED QUEEN command-line runner.

    python scripts/run.py simulate --generations 20
    python scripts/run.py download-elliptic
    python scripts/run.py serve

Runs the full co-evolutionary loop headless with a live Rich console, or serves
the API for the dashboard.
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import typer
from rich.console import Console
from rich.table import Table

from redqueen.config import Config

app = typer.Typer(add_completion=False, help="RED QUEEN — co-evolutionary AML sandbox")
console = Console()


@app.command()
def simulate(
    generations: int = 20,
    background_nodes: int = 4000,
    population: int = 8,
    schemes_per_gen: int = 8,
    backend: str = "mock",
    holdout_every: int = 4,
    seed: int = 1337,
):
    """Run the loop and stream a live console table of each generation."""
    cfg = Config()
    cfg.loop.generations = generations
    cfg.loop.background_nodes = background_nodes
    cfg.loop.schemes_per_generation = schemes_per_gen
    cfg.loop.holdout_eval_every = holdout_every
    cfg.loop.seed = seed
    cfg.adversary.population_size = population
    cfg.adversary.backend = backend

    from redqueen.orchestrator.loop import RedQueenLoop

    console.rule("[bold red]RED QUEEN[/] — co-evolutionary AML sandbox")
    loop = RedQueenLoop(cfg)
    console.print(f"Run id: [cyan]{loop.run_id}[/]  device=[green]{cfg.device}[/]")
    loop.bootstrap()
    console.print(f"Bootstrapped detector  |  embeddings=[yellow]{loop.kb.embed_mode}[/]  "
                  f"|  adversary=[yellow]{loop.adversary.name}[/]")

    table = Table(title="Generations", show_lines=False)
    for col in ["gen", "evasion", "partial", "meanA", "fitness", "novelty",
                "realism", "promoted", "codex", "PR-AUC", "TTD"]:
        table.add_column(col, justify="right")

    for m in loop.run(generations):
        table.add_row(
            str(m.generation), f"{m.evasion_rate:.2f}", f"{m.partial_evasion_rate:.2f}",
            f"{m.mean_head_a:.2f}", f"{m.mean_fitness:.2f}", f"{m.mean_novelty:.2f}",
            f"{m.mean_realism:.2f}", str(m.n_promoted), str(m.codex_size),
            "—" if m.holdout_pr_auc != m.holdout_pr_auc else f"{m.holdout_pr_auc:.3f}",
            "—" if m.mean_time_to_detection != m.mean_time_to_detection else f"{m.mean_time_to_detection:.1f}",
        )
        console.clear()
        console.print(table)

    osc = loop.oscillation()
    console.rule("Result")
    console.print(f"[bold]{osc.verdict}[/]  (sign-changes={osc.sign_changes}, "
                  f"amplitude={osc.amplitude:.2f}, mean evasion={osc.mean_evasion:.2f})")
    console.print("Codex summary:", loop.codex.summary())
    console.print(f"State written to: [cyan]{loop.run_path/'state.json'}[/]")


@app.command()
def download_elliptic():
    """Pre-download and cache the real Elliptic Bitcoin dataset."""
    from redqueen.data.elliptic import load_elliptic
    console.print("Downloading / parsing Elliptic (first run is slow)…")
    d = load_elliptic()
    console.print("Done:", d["graph"].stats())


@app.command()
def serve(host: str = "0.0.0.0", port: int = 8000):
    """Serve the API for the dashboard."""
    import uvicorn
    uvicorn.run("api.server:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    app()
