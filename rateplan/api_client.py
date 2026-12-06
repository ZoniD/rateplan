"""httpx-klient til API'et. Bruges af både Streamlit og CLI."""

import os
from typing import Any

import httpx
from dotenv import load_dotenv


class ApiError(Exception):
    """En fejl, der kan vises direkte til brugeren."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class RateplanApiClient:
    def __init__(self, base_url: str, api_key: str, timeout: float = 5.0) -> None:
        self._client = httpx.Client(
            base_url=base_url, headers={"X-API-Key": api_key}, timeout=timeout
        )

    @classmethod
    def from_env(cls) -> "RateplanApiClient":
        load_dotenv()
        return cls(
            base_url=os.environ.get("API_URL", "http://127.0.0.1:5000"),
            api_key=os.environ.get("API_KEY", ""),
        )

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.ConnectError as error:
            raise ApiError("Kan ikke forbinde til serveren. Kører API'et?") from error
        except httpx.TimeoutException as error:
            raise ApiError("Serveren svarede ikke i tide. Prøv igen.") from error
        except httpx.RequestError as error:
            raise ApiError(f"Netværksfejl: {error}") from error

        if response.status_code >= 400:
            raise ApiError(self._error_message(response), response.status_code)
        if response.status_code == 204:
            return None
        return response.json()

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        try:
            body = response.json()
        except ValueError:
            return f"Uventet fejl fra serveren (HTTP {response.status_code})"
        message = body.get("error", f"HTTP {response.status_code}")
        details = body.get("details")
        if details:
            first = details[0]
            location = " → ".join(str(part) for part in first.get("loc", []))
            message += f": {location} {first.get('msg', '')}".rstrip()
        return message

    def login(self, username: str, password: str) -> dict[str, Any]:
        return self._request(
            "POST", "/auth/login", json={"username": username, "password": password}
        )

    def list_projects(self) -> list[dict[str, Any]]:
        return self._request("GET", "/projects")

    def get_project(self, project_id: int) -> dict[str, Any]:
        return self._request("GET", f"/projects/{project_id}")

    def preview_project(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/projects/preview", json=payload)

    def create_project(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/projects", json=payload)

    def delete_project(self, project_id: int) -> None:
        self._request("DELETE", f"/projects/{project_id}")

    def installments_for_month(self, month: str) -> list[dict[str, Any]]:
        return self._request("GET", "/installments", params={"month": month})

    def invoice_installment(self, installment_id: int) -> dict[str, Any]:
        return self._request("POST", f"/installments/{installment_id}/invoice")
