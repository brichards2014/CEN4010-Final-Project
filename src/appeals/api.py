"""HTTP API (Starlette)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from .access import authenticate
from .config import Settings
from .db import connect
from .errors import Invalid, ServiceError
from .extraction import ExtractorUnavailable, LLMExtractor
from .knowledge import load_knowledge
from .seed import demo_tokens, seed_demo
from .service import Service

STATIC = Path(__file__).parent / "static"


def _build_extractor(settings: Settings):
    if settings.anthropic_api_key:
        try:
            return LLMExtractor(settings.anthropic_api_key, settings.llm_model, settings.llm_timeout_seconds)
        except ExtractorUnavailable:
            return None
    return None


def create_app(settings: Settings | None = None, extractor="auto", clock=None) -> Starlette:
    settings = settings or Settings.from_env()
    conn = connect(settings.db_path)
    kb = load_knowledge(settings.knowledge_path)
    if settings.demo_mode:
        seed_demo(conn)
    if extractor == "auto":
        extractor = _build_extractor(settings)
    state = {"clock": clock}

    def svc(request: Request) -> Service:
        c = state["clock"]
        as_of = request.query_params.get("as_of")
        if as_of and settings.allow_as_of:
            try:
                fixed = datetime.fromisoformat(as_of).replace(tzinfo=timezone.utc)
            except ValueError as exc:
                raise Invalid("as_of must be an ISO date.") from exc
            c = lambda: fixed  # noqa: E731
        return Service(conn, settings, kb, extractor, c)

    def user_of(request: Request):
        header = request.headers.get("authorization", "")
        token = header[7:] if header.lower().startswith("bearer ") else None
        return authenticate(conn, token)

    async def body(request: Request) -> dict:
        try:
            data = await request.json()
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise Invalid("Request body must be valid JSON.") from exc
        if not isinstance(data, dict):
            raise Invalid("Request body must be a JSON object.")
        return data

    def cid(request: Request) -> int:
        try:
            return int(request.path_params["case_id"])
        except ValueError as exc:
            raise Invalid("Case id must be a number.") from exc

    async def index(request):
        return HTMLResponse((STATIC / "index.html").read_text(encoding="utf-8"))

    async def health(request):
        return JSONResponse({"status": "ok", "extractor": "llm" if extractor else "rules"})

    async def meta(request):
        return JSONResponse(
            {"categories": kb.categories, "other_allowed": True, "basis_options": kb.basis_options(),
             "contact": settings.contact_role, "knowledge_provenance": kb.provenance}
        )

    async def demo_users(request):
        if not settings.demo_mode:
            return JSONResponse({"error": "not_found", "message": "Not found."}, status_code=404)
        return JSONResponse(demo_tokens())

    async def submit(request):
        return JSONResponse(svc(request).submit_case(user_of(request), await body(request)), status_code=201)

    async def list_cases(request):
        return JSONResponse(svc(request).list_cases(user_of(request)))

    async def get_case(request):
        return JSONResponse(svc(request).get_case(user_of(request), cid(request)))

    async def dispose(request):
        data = await body(request)
        try:
            item_id = int(request.path_params["item_id"])
        except ValueError as exc:
            raise Invalid("Item id must be a number.") from exc
        return JSONResponse(
            svc(request).dispose_item(user_of(request), cid(request), item_id, str(data.get("disposition", "")), data.get("edited_value"))
        )

    async def lookup(request):
        return JSONResponse(svc(request).records_lookup(user_of(request), cid(request)))

    async def escalate(request):
        return JSONResponse(svc(request).escalate(user_of(request), cid(request)))

    async def complete(request):
        return JSONResponse(svc(request).complete_review(user_of(request), cid(request), await body(request)))

    async def decide(request):
        return JSONResponse(svc(request).decide(user_of(request), cid(request), await body(request)))

    async def report(request):
        return JSONResponse(svc(request).report(user_of(request)))

    async def audit_view(request):
        raw = request.query_params.get("case_id")
        return JSONResponse(svc(request).audit_log(user_of(request), int(raw) if raw and raw.isdigit() else None))

    async def service_error(request, exc: ServiceError):
        return JSONResponse({"error": exc.code, "message": exc.message}, status_code=exc.status)

    routes = [
        Route("/", index),
        Route("/api/health", health),
        Route("/api/meta", meta),
        Route("/api/demo/users", demo_users),
        Route("/api/cases", submit, methods=["POST"]),
        Route("/api/cases", list_cases, methods=["GET"]),
        Route("/api/cases/{case_id}", get_case),
        Route("/api/cases/{case_id}/items/{item_id}/disposition", dispose, methods=["POST"]),
        Route("/api/cases/{case_id}/records-lookup", lookup, methods=["POST"]),
        Route("/api/cases/{case_id}/escalate", escalate, methods=["POST"]),
        Route("/api/cases/{case_id}/complete-review", complete, methods=["POST"]),
        Route("/api/cases/{case_id}/decision", decide, methods=["POST"]),
        Route("/api/report", report),
        Route("/api/audit", audit_view),
    ]
    app = Starlette(routes=routes, exception_handlers={ServiceError: service_error})
    app.state.conn = conn
    return app
