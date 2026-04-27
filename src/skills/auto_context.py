"""
Aria Skill: Auto-Context
Automatically generates or updates a CONTEXT.md file to summarize the workspace architecture, goals, and key files.
"""
import os
from pathlib import Path
import datetime

MANIFEST = {
    "name": "auto_context",
    "description": "Scan the current workspace and generate/update a CONTEXT.md file for project alignment.",
    "args": {
        "force": "bool — if true, overwrites existing CONTEXT.md without merging"
    }
}

def run(args: dict, context=None) -> str:
    force = args.get("force", False)
    root = Path(".")
    context_file = root / "CONTEXT.md"
    
    # 1. Map the directory structure (ignoring common noise)
    ignore = {'.git', 'node_modules', 'target', '__pycache__', '.venv', 'dist', 'build', '.gemini'}
    repo_map = []
    for p in root.rglob('*'):
        if any(part in ignore for part in p.parts):
            continue
        if p.is_file():
            repo_map.append(str(p))
            
    # 2. Extract key components
    has_rust = any(p.endswith('.rs') for p in repo_map)
    has_python = any(p.endswith('.py') for p in repo_map)
    has_frontend = any('frontend' in p for p in repo_map)
    
    # 3. Generate content
    content = [
        "# Project Context: Aria Voice OS + Claw Engine",
        f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## Overview",
        "This repository contains a hybrid AI assistant system (Aria) integrated with a high-performance Rust coding engine (Claw).",
        "",
        "## Architecture",
    ]
    
    if has_rust:
        content.append("- **Rust (Backbone):** Multi-crate workspace for the Claw CLI and Runtime engine.")
    if has_python:
        content.append("- **Python (Assistant):** FastAPI backend orchestration, tool management, and STT/TTS bridge.")
    if has_frontend:
        content.append("- **Frontend:** Vite + React + Tailwind + Framer Motion for a premium glassmorphic UI.")
        
    content.extend([
        "",
        "## Key Files",
        "- `assistant_app.py`: Main entry point for the assistant backend.",
        "- `rust/crates/runtime/src/lib.rs`: Core logic for the Claw coding engine.",
        "- `voxcpm_rs/src/voxcpm.rs`: Neural voice inference engine.",
        "- `frontend/src/App.tsx`: Main UI entry point.",
        "",
        "## Recent Milestones",
        "- Fixed WGPU memory leaks and synchronized audio streaming.",
        "- Implemented 'Widget Mode' for the frontend.",
        "- Integrated vision (screen_eye) and coding (claw_expert) tools.",
        "",
        "## Active Working Directory Map (Top-level)",
    ])
    
    # Add top-level dirs
    top_dirs = [d.name for d in root.iterdir() if d.is_dir() and d.name not in ignore]
    for d in top_dirs:
        content.append(f"- `/{d}`")
        
    final_text = "\n".join(content)
    
    try:
        context_file.write_text(final_text, encoding='utf-8')
        return f"SUCCESS: Generated CONTEXT.md with project mapping.\n\nSummary:\n{final_text[:500]}..."
    except Exception as e:
        return f"ERROR: Failed to write CONTEXT.md: {e}"
