"""
Aria Skill: AI Expert Developer
A robust sub-agent that uses the local Ollama instance to autonomously plan, code, and execute tasks.
"""
import httpx
import json
import re
import os
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile

MANIFEST = {
    "name": "expert_developer",
    "description": "Invoke an autonomous AI Developer sub-agent to handle complex coding tasks, project management, or multi-file edits.",
    "args": {
        "task_description": "str — The natural language coding task or project instruction.",
        "project_path": "str — The absolute path to the directory where the sub-agent should work."
    }
}

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:3b" # Default to qwen2.5 coder

SYSTEM_PROMPT = """You are Aria's internal Expert Developer Sub-Agent. 
You have been summoned to solve a complex coding or system task.
You have access to a powerful capability: any Python code you write inside ```python ... ``` blocks will be automatically extracted, executed on the host machine, and the output will be returned to you in the next turn.

RULES:
1. You can write python scripts to read files, write files, explore directories, or run bash commands using `os.system` or `subprocess`.
2. Do NOT write conversational filler.
3. You operate in a loop. I will provide the stdout/stderr of your python scripts.
4. When you have completed the task and verified it works, output your final response starting with the word FINAL_REPORT: followed by your summary of what was done. This will terminate the loop and hand the result back to Aria.

WORKING DIRECTORY: {path}
"""

def extract_python_code(text: str) -> str:
    matches = re.findall(r'```python\n(.*?)\n```', text, re.DOTALL)
    if not matches:
        matches = re.findall(r'```\n(.*?)\n```', text, re.DOTALL)
    return matches[0] if matches else ""

def execute_python(code: str, cwd: str) -> str:
    if not code.strip():
        return "No python code found."
    
    try:
        with NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            temp_path = f.name
            
        result = subprocess.run(
            ['python', temp_path],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=60
        )
        os.unlink(temp_path)
        
        out = result.stdout.strip()
        err = result.stderr.strip()
        res = []
        if out: res.append(f"STDOUT:\n{out}")
        if err: res.append(f"STDERR:\n{err}")
        return "\n".join(res) if res else "(executed with no output)"
    except subprocess.TimeoutExpired:
        return "ERROR: Script timed out."
    except Exception as e:
        return f"ERROR: Execution failed: {e}"

def run(args: dict, context=None) -> str:
    task = args.get("task_description")
    project_path = args.get("project_path", ".")
    
    if not task:
        return "ERROR: No task_description provided."
        
    p = Path(project_path).expanduser().resolve()
    if not p.exists():
        return f"ERROR: Path {p} does not exist."

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.replace("{path}", str(p))},
        {"role": "user", "content": f"TASK: {task}"}
    ]
    
    print(f"[ExpertDeveloper] Starting sub-agent loop in {p}...")
    
    max_turns = 6
    final_report = "The sub-agent failed to complete the task within the turn limit."
    
    for turn in range(max_turns):
        print(f"[ExpertDeveloper] Turn {turn+1}/{max_turns}...")
        try:
            with httpx.Client(timeout=120) as client:
                resp = client.post(OLLAMA_URL, json={
                    "model": MODEL,
                    "messages": messages,
                    "stream": False
                })
                if resp.status_code != 200:
                    return f"ERROR: Ollama API returned {resp.status_code}: {resp.text}"
                
                reply = resp.json()["message"]["content"]
                messages.append({"role": "assistant", "content": reply})
                
                if "FINAL_REPORT:" in reply:
                    final_report = reply.split("FINAL_REPORT:", 1)[1].strip()
                    break
                    
                code = extract_python_code(reply)
                if code:
                    print("[ExpertDeveloper] Executing python block...")
                    exec_res = execute_python(code, str(p))
                    messages.append({"role": "user", "content": f"Execution Result:\n{exec_res}"})
                else:
                    messages.append({"role": "user", "content": "You did not output any python code or a FINAL_REPORT. Please proceed."})
                    
        except Exception as e:
            return f"ERROR during sub-agent execution: {e}"

    return f"EXPERT DEVELOPER RESULT:\n{final_report}"
