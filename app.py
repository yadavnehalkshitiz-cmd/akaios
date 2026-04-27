"""
Claw-Code Parity — Local Web App
FastAPI backend that exposes the Python porting workspace as a REST API
and serves the single-page dashboard UI.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ── import the src workspace package ─────────────────────────────────────────
from src.commands import (
    PORTED_COMMANDS,
    find_commands,
    get_command,
    execute_command,
    get_commands,
)
from src.tools import (
    PORTED_TOOLS,
    find_tools,
    get_tool,
    execute_tool,
    get_tools,
)
from src.port_manifest import build_port_manifest
from src.query_engine import QueryEnginePort
from src.runtime import PortRuntime
from src.setup import run_setup
from src.parity_audit import run_parity_audit
from src.bootstrap_graph import build_bootstrap_graph
from src.command_graph import build_command_graph
from src.tool_pool import assemble_tool_pool
from src.permissions import ToolPermissionContext
from src.session_store import load_session
from src.system_init import build_system_init_message

# ── app init ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Claw-Code Parity",
    description="Local dashboard for the Claude Code Python porting workspace",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Pydantic schemas ──────────────────────────────────────────────────────────
class RouteRequest(BaseModel):
    prompt: str
    limit: int = 5

class BootstrapRequest(BaseModel):
    prompt: str
    limit: int = 5

class TurnLoopRequest(BaseModel):
    prompt: str
    limit: int = 5
    max_turns: int = 3
    structured_output: bool = False

class ExecCommandRequest(BaseModel):
    name: str
    prompt: str = ""

class ExecToolRequest(BaseModel):
    name: str
    payload: str = ""

# ── API routes ────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "timestamp": time.time(), "workspace": "claw-code-parity"}


@app.get("/api/summary")
def summary() -> dict:
    manifest = build_port_manifest()
    engine = QueryEnginePort(manifest=manifest)
    text = engine.render_summary()
    return {"summary": text}


@app.get("/api/manifest")
def manifest() -> dict:
    m = build_port_manifest()
    return {
        "src_root": str(m.src_root),
        "total_python_files": m.total_python_files,
        "top_level_modules": [
            {"name": s.name, "file_count": s.file_count, "notes": s.notes}
            for s in m.top_level_modules
        ],
    }


@app.get("/api/commands")
def commands(
    limit: int = Query(30),
    query: str | None = Query(None),
    no_plugin: bool = Query(False),
    no_skill: bool = Query(False),
) -> dict:
    if query:
        results = find_commands(query, limit)
    else:
        results = list(get_commands(include_plugin_commands=not no_plugin, include_skill_commands=not no_skill)[:limit])
    return {
        "total": len(PORTED_COMMANDS),
        "returned": len(results),
        "commands": [
            {"name": m.name, "source_hint": m.source_hint, "responsibility": m.responsibility, "status": m.status}
            for m in results
        ],
    }


@app.get("/api/commands/{name}")
def get_single_command(name: str) -> dict:
    module = get_command(name)
    if module is None:
        raise HTTPException(status_code=404, detail=f"Command not found: {name}")
    return {"name": module.name, "source_hint": module.source_hint, "responsibility": module.responsibility, "status": module.status}


@app.get("/api/tools")
def tools(
    limit: int = Query(30),
    query: str | None = Query(None),
    simple_mode: bool = Query(False),
    no_mcp: bool = Query(False),
    deny_prefix: list[str] = Query(default=[]),
) -> dict:
    perm = ToolPermissionContext.from_iterables([], deny_prefix) if deny_prefix else None
    if query:
        results = find_tools(query, limit)
    else:
        results = list(get_tools(simple_mode=simple_mode, include_mcp=not no_mcp, permission_context=perm)[:limit])
    return {
        "total": len(PORTED_TOOLS),
        "returned": len(results),
        "tools": [
            {"name": m.name, "source_hint": m.source_hint, "responsibility": m.responsibility, "status": m.status}
            for m in results
        ],
    }


@app.get("/api/tools/{name}")
def get_single_tool(name: str) -> dict:
    module = get_tool(name)
    if module is None:
        raise HTTPException(status_code=404, detail=f"Tool not found: {name}")
    return {"name": module.name, "source_hint": module.source_hint, "responsibility": module.responsibility, "status": module.status}


@app.post("/api/route")
def route(req: RouteRequest) -> dict:
    matches = PortRuntime().route_prompt(req.prompt, limit=req.limit)
    return {
        "prompt": req.prompt,
        "matches": [
            {"kind": m.kind, "name": m.name, "score": m.score, "source_hint": m.source_hint}
            for m in matches
        ],
    }


@app.post("/api/bootstrap")
def bootstrap(req: BootstrapRequest) -> dict:
    session = PortRuntime().bootstrap_session(req.prompt, limit=req.limit)
    return {
        "prompt": req.prompt,
        "context": {
            "python_file_count": session.context.python_file_count,
            "archive_available": session.context.archive_available,
        },
        "setup": {
            "python_version": session.setup.python_version,
            "platform": session.setup.platform_name,
        },
        "routed_matches": [
            {"kind": m.kind, "name": m.name, "score": m.score}
            for m in session.routed_matches
        ],
        "turn_result": {
            "output": session.turn_result.output,
            "stop_reason": session.turn_result.stop_reason,
            "matched_commands": list(session.turn_result.matched_commands),
            "matched_tools": list(session.turn_result.matched_tools),
            "usage": {
                "input_tokens": session.turn_result.usage.input_tokens,
                "output_tokens": session.turn_result.usage.output_tokens,
            },
        },
        "persisted_session_path": session.persisted_session_path,
        "markdown": session.as_markdown(),
    }


@app.post("/api/turn-loop")
def turn_loop(req: TurnLoopRequest) -> dict:
    results = PortRuntime().run_turn_loop(
        req.prompt, limit=req.limit, max_turns=req.max_turns, structured_output=req.structured_output
    )
    return {
        "prompt": req.prompt,
        "turns": [
            {
                "index": i + 1,
                "output": r.output,
                "stop_reason": r.stop_reason,
                "matched_commands": list(r.matched_commands),
                "matched_tools": list(r.matched_tools),
            }
            for i, r in enumerate(results)
        ],
    }


@app.post("/api/exec-command")
def exec_command(req: ExecCommandRequest) -> dict:
    result = execute_command(req.name, req.prompt)
    return {"name": result.name, "handled": result.handled, "message": result.message}


@app.post("/api/exec-tool")
def exec_tool_ep(req: ExecToolRequest) -> dict:
    result = execute_tool(req.name, req.payload)
    return {"name": result.name, "handled": result.handled, "message": result.message}


@app.get("/api/setup")
def setup_report() -> dict:
    report = run_setup()
    return {
        "python_version": report.setup.python_version,
        "implementation": report.setup.implementation,
        "platform": report.setup.platform_name,
        "trusted": report.trusted,
        "cwd": str(report.cwd),
        "startup_steps": list(report.setup.startup_steps()),
        "prefetches": [{"name": p.name, "detail": p.detail} for p in report.prefetches],
        "deferred_init": report.deferred_init.as_lines(),
        "markdown": report.as_markdown(),
    }


@app.get("/api/parity-audit")
def parity_audit() -> dict:
    result = run_parity_audit()
    return {
        "archive_present": result.archive_present,
        "root_file_coverage": list(result.root_file_coverage),
        "directory_coverage": list(result.directory_coverage),
        "command_entry_ratio": list(result.command_entry_ratio),
        "tool_entry_ratio": list(result.tool_entry_ratio),
        "markdown": result.to_markdown(),
    }


@app.get("/api/bootstrap-graph")
def bootstrap_graph_ep() -> dict:
    graph = build_bootstrap_graph()
    return {"markdown": graph.as_markdown()}


@app.get("/api/command-graph")
def command_graph_ep() -> dict:
    graph = build_command_graph()
    return {"markdown": graph.as_markdown()}


@app.get("/api/tool-pool")
def tool_pool_ep() -> dict:
    pool = assemble_tool_pool()
    return {"markdown": pool.as_markdown()}


@app.get("/api/system-init")
def system_init_ep() -> dict:
    msg = build_system_init_message(trusted=True)
    return {"message": msg}


# ── Dashboard UI (served as HTML from root) ───────────────────────────────────
DASHBOARD_HTML = Path(__file__).with_name("dashboard.html")

@app.get("/", response_class=HTMLResponse)
def dashboard():
    if DASHBOARD_HTML.exists():
        return HTMLResponse(DASHBOARD_HTML.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Dashboard not found — run the app with dashboard.html present</h1>", status_code=404)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8742, reload=True)
