"""
Aria Skill: Claw Expert
Integrates the high-performance Rust-based Claw (Claude Code Parity) engine for deep repository analysis and editing.
"""
import subprocess
import os
from pathlib import Path

# Path to the compiled Rust binary
CLAW_BIN = Path("rust/target/release/claw.exe")

MANIFEST = {
    "name": "claw_expert",
    "description": "Invoke the high-performance Claw (Rust) engine for complex coding tasks, repo analysis, or multi-file edits.",
    "args": {
        "prompt": "str — the natural language task for the Claw engine",
        "resume": "bool — if true, resumes the latest session for continuity"
    }
}

def run(args: dict, context=None) -> str:
    prompt = args.get("prompt")
    resume = args.get("resume", False)
    
    if not CLAW_BIN.exists():
        return f"ERROR: Claw binary not found at {CLAW_BIN}. Please ensure the Rust project is built."

    if not prompt:
        return "ERROR: No prompt provided for Claw."

    # Build command
    cmd = [str(CLAW_BIN.absolute())]
    if resume:
        cmd.extend(["--resume", "latest"])
    
    cmd.extend(["prompt", prompt])

    try:
        # Run the command and capture output
        # We use a timeout to prevent the assistant from hanging indefinitely
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120, # 2 minute limit for deep tasks
            encoding='utf-8',
            errors='replace'
        )

        if result.returncode == 0:
            return f"CLAW ENGINE RESULT:\n{result.stdout}"
        else:
            return f"CLAW ENGINE ERROR (Code {result.returncode}):\n{result.stderr}\nSTDOUT: {result.stdout}"

    except subprocess.TimeoutExpired:
        return "ERROR: Claw engine timed out after 120 seconds. The task might be too complex or requires user input."
    except Exception as e:
        return f"ERROR: Failed to invoke Claw engine: {e}"
