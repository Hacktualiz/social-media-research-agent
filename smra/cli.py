"""Rich CLI for the Social Media Research Agent."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from smra.models import MissionBrief, Platform
from smra.orchestrator import ResearchOrchestrator

app = typer.Typer(help="Social Media Research Agent — recherche et veille vérifiées")
console = Console()


@app.command()
def research(
    subject: str = typer.Argument(..., help="Sujet de la recherche (ex: 'vibe coding')"),
    platforms: str = typer.Option(
        "linkedin,tiktok,youtube,reddit,x", "--platforms", "-p",
        help="Plateformes séparées par des virgules",
    ),
    period: int = typer.Option(30, "--period", "-d", help="Période en jours"),
    language: str = typer.Option("fr", "--language", "-l"),
    objective: str = typer.Option("Comprendre ce qui se dit autour du sujet.", "--objective"),
    workspace: Path = typer.Option(Path("research_missions"), "--workspace", "-w"),
):
    """Lancer une mission de recherche et produire un rapport + dataset."""
    plats: List[Platform] = []
    for p in platforms.split(","):
        p = p.strip().lower()
        try:
            plats.append(Platform(p))
        except ValueError:
            console.print(f"[yellow]Plateforme inconnue ignorée : {p}[/yellow]")

    brief = MissionBrief(
        subject=subject, objective=objective, platforms=plats,
        period_days=period, language=language,
    )
    orch = ResearchOrchestrator()
    mission = orch.new_mission(brief)

    def on_event(stage: str, msg: str) -> None:
        console.print(f"  [cyan]• [{stage}][/cyan] {msg}")

    console.print(Panel.fit(
        f"[bold]Sujet :[/bold] {subject}\n[bold]Plateformes :[/bold] {platforms}\n"
        f"[bold]Période :[/bold] {period} jours",
        title="Social Media Research Agent",
    ))
    result = asyncio.run(orch.execute(mission, workspace=workspace, event_callback=on_event))

    table = Table(title="Couverture des plateformes", show_lines=True)
    table.add_column("Plateforme", style="magenta")
    table.add_column("Méthode", style="cyan")
    table.add_column("Statut", style="white")
    for c in result.coverage.platforms:
        color = {"AVAILABLE": "green", "LIMITED": "yellow", "UNAVAILABLE": "red",
                 "WAITING_FOR_HUMAN": "orange3"}.get(c.status.value, "white")
        table.add_row(c.platform.value, c.access_method.value, f"[{color}]{c.status.value}[/{color}]")
    console.print(table)

    console.print(f"\n[bold]Statut final :[/bold] [bold magenta]{result.final_status.value}[/bold magenta]")
    console.print(result.status_summary)
    console.print(f"Contenus retenus : {len(result.records)} | Preuves : {len(result.evidence)} | Affirmations : {len(result.claims)}")
    console.print(f"Livrables : {workspace}/{mission.id}/")


@app.command()
def ui(host: str = "127.0.0.1", port: int = 8000):
    """Lancer les portails (demandeur + console opérateur)."""
    import threading
    import time
    import webbrowser

    import uvicorn

    url = f"http://{host}:{port}"
    console.print(f"[bold green]Portail :[/bold green] [cyan]{url}[/cyan]   "
                  f"[bold green]Console :[/bold green] [cyan]{url}/admin[/cyan]")
    threading.Thread(
        target=lambda: (time.sleep(1.0), webbrowser.open(url)), daemon=True
    ).start()
    uvicorn.run("smra.api:app", host=host, port=port, log_level="info")


@app.command("self-audit")
def self_audit(
    export: Path = typer.Argument(..., help="Fichier ou dossier d'export officiel de la plateforme"),
    platform: Optional[str] = typer.Option(None, "--platform", "-p",
        help="linkedin|facebook|instagram|x|tiktok (déduit du nom de fichier sinon)"),
    workspace: Path = typer.Option(Path("research_missions"), "--workspace", "-w"),
):
    """Audit de profil sur VOS propres comptes, à partir des exports officiels.

    Aucune capture automatisée : les données viennent de « Télécharger vos données ».
    """
    from smra.importers import UnsupportedExport, import_directory, import_export
    from smra.models import Platform
    from smra.self_audit import build_self_audit, write_self_audit

    plat = None
    if platform:
        try:
            plat = Platform(platform.lower())
        except ValueError:
            console.print(f"[red]Plateforme inconnue : {platform}[/red]")
            raise typer.Exit(code=1)

    try:
        if export.is_dir():
            records = import_directory(export, plat)
        else:
            records = import_export(export, plat)
    except UnsupportedExport as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)

    if not records:
        console.print("[yellow]Aucun contenu importé — vérifiez le format de l'export.[/yellow]")
        raise typer.Exit(code=1)

    audit = build_self_audit(records, platform_label=platform or "auto")
    written = write_self_audit(audit, records, workspace)

    console.print(Panel.fit(
        f"[bold]Contenus analysés :[/bold] {audit['posts']}\n"
        f"[bold]Plateformes :[/bold] {audit['per_platform']}\n"
        f"[bold]Période :[/bold] {str(audit['date_min'])[:10]} → {str(audit['date_max'])[:10]}\n"
        f"[bold]Cadence :[/bold] {audit['posts_per_month']} publications/mois\n"
        f"[bold]Sentiment :[/bold] {audit['sentiment']}",
        title="Audit de profil — mes comptes",
    ))
    console.print(f"Livrables : {workspace}/self_audit/")
    for f in written:
        console.print(f"  • {f}")


if __name__ == "__main__":
    app()
