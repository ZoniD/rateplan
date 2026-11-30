"""SQLite-lagring. Al SQL i projektet ligger i denne fil."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from rateplan.domain import ProjectDefinition, RatePlan

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    customer_name   TEXT NOT NULL,
    customer_number INTEGER NOT NULL,
    definition_json TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS installments (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id       INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    number           INTEGER NOT NULL,
    phase_name       TEXT NOT NULL,
    month            TEXT NOT NULL,
    amount           TEXT NOT NULL,
    own_share        TEXT NOT NULL,
    sub_amounts_json TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'planned',
    invoice_number   TEXT
);
CREATE INDEX IF NOT EXISTS idx_installments_month ON installments(month);
CREATE TABLE IF NOT EXISTS users (
    username      TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL
);
"""


class ProjectLockedError(Exception):
    """Projektet har fakturerede rater og må ikke slettes."""


class AlreadyInvoicedError(Exception):
    """Raten er allerede faktureret."""


@dataclass(frozen=True)
class StoredInstallment:
    id: int
    project_id: int
    project_name: str
    customer_name: str
    customer_number: int
    number: int
    phase_name: str
    month: date
    amount: Decimal
    own_share: Decimal
    sub_amounts: dict[str, Decimal]
    status: str
    invoice_number: str | None


@dataclass(frozen=True)
class StoredProject:
    id: int
    name: str
    customer_name: str
    customer_number: int
    installments: list[StoredInstallment]

    @property
    def total_fee(self) -> Decimal:
        return sum((i.amount for i in self.installments), Decimal("0"))

    @property
    def invoiced_count(self) -> int:
        return sum(1 for i in self.installments if i.status == "invoiced")


_INSTALLMENT_SELECT = """
SELECT i.*, p.name AS project_name, p.customer_name, p.customer_number
FROM installments i JOIN projects p ON p.id = i.project_id
"""


def _row_to_installment(row: sqlite3.Row) -> StoredInstallment:
    return StoredInstallment(
        id=row["id"],
        project_id=row["project_id"],
        project_name=row["project_name"],
        customer_name=row["customer_name"],
        customer_number=row["customer_number"],
        number=row["number"],
        phase_name=row["phase_name"],
        month=date.fromisoformat(row["month"]),
        amount=Decimal(row["amount"]),
        own_share=Decimal(row["own_share"]),
        sub_amounts={k: Decimal(v) for k, v in json.loads(row["sub_amounts_json"]).items()},
        status=row["status"],
        invoice_number=row["invoice_number"],
    )


class ProjectRepository:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def init_schema(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    def add_project(
        self, definition: ProjectDefinition, definition_json: str, plan: RatePlan
    ) -> int:
        with self._connect() as db:
            cursor = db.execute(
                "INSERT INTO projects (name, customer_name, customer_number, definition_json)"
                " VALUES (?, ?, ?, ?)",
                (
                    definition.name,
                    definition.customer_name,
                    definition.customer_number,
                    definition_json,
                ),
            )
            project_id = cursor.lastrowid
            assert project_id is not None
            db.executemany(
                "INSERT INTO installments (project_id, number, phase_name, month, amount,"
                " own_share, sub_amounts_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        project_id,
                        i.number,
                        i.phase_name,
                        i.month.isoformat(),
                        str(i.amount),
                        str(i.own_share),
                        json.dumps({k: str(v) for k, v in i.sub_amounts.items()}),
                    )
                    for i in plan.installments
                ],
            )
            return project_id

    def list_projects(self) -> list[StoredProject]:
        with self._connect() as db:
            projects = db.execute("SELECT * FROM projects ORDER BY name").fetchall()
            rows = db.execute(_INSTALLMENT_SELECT + " ORDER BY i.number").fetchall()
        installments = [_row_to_installment(r) for r in rows]
        return [
            StoredProject(
                id=p["id"],
                name=p["name"],
                customer_name=p["customer_name"],
                customer_number=p["customer_number"],
                installments=[i for i in installments if i.project_id == p["id"]],
            )
            for p in projects
        ]

    def get_project(self, project_id: int) -> StoredProject | None:
        with self._connect() as db:
            p = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            if p is None:
                return None
            rows = db.execute(
                _INSTALLMENT_SELECT + " WHERE i.project_id = ? ORDER BY i.number", (project_id,)
            ).fetchall()
        return StoredProject(
            id=p["id"],
            name=p["name"],
            customer_name=p["customer_name"],
            customer_number=p["customer_number"],
            installments=[_row_to_installment(r) for r in rows],
        )

    def delete_project(self, project_id: int) -> bool:
        with self._connect() as db:
            invoiced = db.execute(
                "SELECT COUNT(*) FROM installments WHERE project_id = ? AND status = 'invoiced'",
                (project_id,),
            ).fetchone()[0]
            if invoiced:
                raise ProjectLockedError("Projektet har fakturerede rater og kan ikke slettes")
            cursor = db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            return cursor.rowcount > 0

    def installments_for_month(self, month: date) -> list[StoredInstallment]:
        with self._connect() as db:
            rows = db.execute(
                _INSTALLMENT_SELECT + " WHERE i.month = ? ORDER BY p.name, i.number",
                (month.isoformat(),),
            ).fetchall()
        return [_row_to_installment(r) for r in rows]

    def get_installment(self, installment_id: int) -> StoredInstallment | None:
        with self._connect() as db:
            row = db.execute(_INSTALLMENT_SELECT + " WHERE i.id = ?", (installment_id,)).fetchone()
        return _row_to_installment(row) if row else None

    def mark_invoiced(self, installment_id: int, invoice_number: str) -> None:
        with self._connect() as db:
            cursor = db.execute(
                "UPDATE installments SET status = 'invoiced', invoice_number = ?"
                " WHERE id = ? AND status = 'planned'",
                (invoice_number, installment_id),
            )
            if cursor.rowcount == 0:
                raise AlreadyInvoicedError("Raten er allerede faktureret")

    def add_user(self, username: str, password_hash: str) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, password_hash),
            )

    def get_password_hash(self, username: str) -> str | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT password_hash FROM users WHERE username = ?", (username,)
            ).fetchone()
        return row["password_hash"] if row else None
