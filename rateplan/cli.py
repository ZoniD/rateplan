"""Kommandolinjeværktøjet `rateplan` (typer + rich)."""

import json
import sqlite3
from datetime import date
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table
from werkzeug.security import generate_password_hash

from rateplan.api_client import ApiError, RateplanApiClient
from rateplan.config import ConfigError, Settings
from rateplan.database import ProjectRepository
from rateplan.money import format_kr

app = typer.Typer(help="Rateplan – betalingsplaner for rådgiverhonorarer.", no_args_is_help=True)
console = Console()


@app.command()
def due(
    month: Annotated[
        str | None, typer.Option(help="Måned som ÅÅÅÅ-MM. Standard: denne måned")
    ] = None,
) -> None:
    """Vis de rater, der skal faktureres i en given måned."""
    month = month or date.today().strftime("%Y-%m")
    try:
        rows = RateplanApiClient.from_env().installments_for_month(month)
    except ApiError as error:
        console.print(f"[red]Fejl:[/red] {error}")
        raise typer.Exit(code=1) from error

    if not rows:
        console.print(f"Ingen rater i {month}.")
        return

    table = Table(title=f"Rater til fakturering – {month}")
    for column in ("Projekt", "Rate", "Fase", "Beløb", "Status", "Fakturanr."):
        table.add_column(column)
    for r in rows:
        table.add_row(
            r["project_name"],
            str(r["number"]),
            r["phase_name"],
            format_kr(r["amount"]),
            r["status"],
            r["invoice_number"] or "–",
        )
    console.print(table)


@app.command("import")
def import_project(file: Annotated[Path, typer.Argument(help="JSON-fil med et projekt")]) -> None:
    """Opret et projekt ud fra en JSON-fil (fx examples/eksempelprojekt.json)."""
    try:
        payload = json.loads(file.read_text(encoding="utf-8"))
        project = RateplanApiClient.from_env().create_project(payload)
    except FileNotFoundError as error:
        console.print(f"[red]Filen findes ikke:[/red] {file}")
        raise typer.Exit(code=1) from error
    except json.JSONDecodeError as error:
        console.print(f"[red]Ugyldig JSON:[/red] {error}")
        raise typer.Exit(code=1) from error
    except ApiError as error:
        console.print(f"[red]Fejl:[/red] {error}")
        raise typer.Exit(code=1) from error

    console.print(
        f"[green]Oprettet:[/green] {project['name']} (id {project['id']}), "
        f"{len(project['installments'])} rater, i alt {format_kr(project['total_fee'])}"
    )


@app.command("create-user")
def create_user(username: Annotated[str, typer.Argument(help="Brugernavn")]) -> None:
    """Opret en bruger direkte i databasen (køres på serveren)."""
    password = typer.prompt("Kodeord", hide_input=True, confirmation_prompt=True)
    if len(password) < 8:
        console.print("[red]Kodeordet skal være mindst 8 tegn.[/red]")
        raise typer.Exit(code=1)

    try:
        repo = ProjectRepository(Settings.from_env().database_path)
        repo.init_schema()
        repo.add_user(username, generate_password_hash(password))
    except ConfigError as error:
        console.print(f"[red]Konfigurationsfejl:[/red] {error}")
        raise typer.Exit(code=1) from error
    except sqlite3.IntegrityError as error:
        console.print(f"[red]Brugeren '{username}' findes allerede.[/red]")
        raise typer.Exit(code=1) from error

    console.print(f"[green]Bruger '{username}' oprettet.[/green]")
