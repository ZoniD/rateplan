"""Flask REST API'et. Tyndt lag: validér input, kald motor/database, returnér JSON."""

import hmac
import json
from datetime import date

from flask import Flask, request
from pydantic import ValidationError
from werkzeug.security import check_password_hash

from rateplan.calculator import CalculationError, build_rate_plan
from rateplan.config import Settings
from rateplan.database import (
    AlreadyInvoicedError,
    ProjectLockedError,
    ProjectRepository,
    StoredProject,
)
from rateplan.invoicing import InvoiceClient, InvoiceDraft, InvoicingError, build_invoice_client
from rateplan.schemas import (
    InstallmentOut,
    LoginIn,
    PlanOut,
    ProjectIn,
    ProjectOut,
    ProjectSummaryOut,
)

PUBLIC_PATHS = {"/health"}


def parse_month(text: str) -> date:
    """'2027-03' -> date(2027, 3, 1). Kaster ValueError ved ugyldigt input."""
    year, month = text.split("-")
    return date(int(year), int(month), 1)


def project_to_out(project: StoredProject) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        name=project.name,
        customer_name=project.customer_name,
        customer_number=project.customer_number,
        total_fee=project.total_fee,
        installments=[InstallmentOut.model_validate(i) for i in project.installments],
    )


def create_app(
    settings: Settings | None = None, invoice_client: InvoiceClient | None = None
) -> Flask:
    settings = settings or Settings.from_env()
    repo = ProjectRepository(settings.database_path)
    repo.init_schema()
    invoices = invoice_client or build_invoice_client(settings)

    app = Flask(__name__)

    @app.before_request
    def require_api_key():
        if request.path in PUBLIC_PATHS:
            return None
        given = request.headers.get("X-API-Key", "")
        if not hmac.compare_digest(given, settings.api_key):
            return {"error": "Manglende eller forkert API-nøgle"}, 401
        return None

    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError):
        details = json.loads(error.json(include_url=False))
        return {"error": "Ugyldigt input", "details": details}, 400

    @app.errorhandler(CalculationError)
    def handle_calculation_error(error: CalculationError):
        return {"error": str(error)}, 400

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/auth/login")
    def login():
        data = LoginIn.model_validate(request.get_json(silent=True) or {})
        password_hash = repo.get_password_hash(data.username)
        if password_hash is None or not check_password_hash(password_hash, data.password):
            return {"error": "Forkert brugernavn eller kodeord"}, 401
        return {"username": data.username}

    @app.get("/projects")
    def list_projects():
        return [
            ProjectSummaryOut(
                id=p.id,
                name=p.name,
                customer_name=p.customer_name,
                total_fee=p.total_fee,
                installment_count=len(p.installments),
                invoiced_count=p.invoiced_count,
            ).model_dump(mode="json")
            for p in repo.list_projects()
        ]

    @app.post("/projects/preview")
    def preview_project():
        project_in = ProjectIn.model_validate(request.get_json(silent=True) or {})
        plan = build_rate_plan(project_in.to_domain())
        return PlanOut.from_domain(plan).model_dump(mode="json")

    @app.post("/projects")
    def create_project():
        project_in = ProjectIn.model_validate(request.get_json(silent=True) or {})
        definition = project_in.to_domain()
        plan = build_rate_plan(definition)
        project_id = repo.add_project(definition, project_in.model_dump_json(), plan)
        project = repo.get_project(project_id)
        assert project is not None
        return project_to_out(project).model_dump(mode="json"), 201

    @app.get("/projects/<int:project_id>")
    def get_project(project_id: int):
        project = repo.get_project(project_id)
        if project is None:
            return {"error": f"Projekt {project_id} findes ikke"}, 404
        return project_to_out(project).model_dump(mode="json")

    @app.delete("/projects/<int:project_id>")
    def delete_project(project_id: int):
        try:
            deleted = repo.delete_project(project_id)
        except ProjectLockedError as error:
            return {"error": str(error)}, 409
        if not deleted:
            return {"error": f"Projekt {project_id} findes ikke"}, 404
        return "", 204

    @app.get("/installments")
    def installments_for_month():
        try:
            month = parse_month(request.args.get("month", ""))
        except ValueError:
            return {"error": "month skal have formatet ÅÅÅÅ-MM, fx 2027-03"}, 400
        return [
            InstallmentOut.model_validate(i).model_dump(mode="json")
            for i in repo.installments_for_month(month)
        ]

    @app.post("/installments/<int:installment_id>/invoice")
    def invoice_installment(installment_id: int):
        installment = repo.get_installment(installment_id)
        if installment is None:
            return {"error": f"Rate {installment_id} findes ikke"}, 404
        if installment.status != "planned":
            return {"error": "Raten er allerede faktureret"}, 409

        draft = InvoiceDraft(
            customer_number=installment.customer_number,
            customer_name=installment.customer_name,
            invoice_date=date.today(),
            description=(
                f"{installment.project_name} – rate {installment.number}"
                f" ({installment.phase_name}, {installment.month:%m/%Y})"
            ),
            amount=installment.amount,
        )
        try:
            invoice_number = invoices.create_draft(draft)
        except InvoicingError as error:
            return {"error": str(error)}, 502

        try:
            repo.mark_invoiced(installment_id, invoice_number)
        except AlreadyInvoicedError as error:
            return {"error": str(error)}, 409
        return {"invoice_number": invoice_number}, 201

    return app


def main() -> None:
    """Produktionsserver (waitress). Startes med: uv run rateplan-api"""
    from waitress import serve

    settings = Settings.from_env()
    print(f"Rateplan API kører på http://{settings.host}:{settings.port}")
    serve(create_app(settings), host=settings.host, port=settings.port)
