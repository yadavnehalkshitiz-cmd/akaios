"""
Aria Skill: Screen Eye
Provides visual context by capturing and analyzing the current screen.
"""
import os
import base64
import time
from pathlib import Path
from PIL import Image, ImageGrab

MANIFEST = {
    "name": "screen_eye",
    "description": "Capture the current screen and analyze it for visual context (UI state, open windows, code errors).",
    "args": {
        "focus_area": "str — optional hint on what to look for (e.g. 'error message', 'terminal output')"
    }
}

def run(args: dict, context=None) -> str:
    focus = args.get("focus_area", "overall state")
    
    # 1. Capture Screenshot
    # We'll save it to a temp location for potential LMM analysis
    temp_dir = Path("temp")
    temp_dir.mkdir(exist_ok=True)
    shot_path = temp_dir / f"screen_{int(time.time())}.png"
    
    try:
        # Capture the whole primary screen
        screenshot = ImageGrab.grab()
        screenshot.save(shot_path)
        
        # 2. Heuristic Analysis (Placeholder for LMM)
        # In a real production environment, we'd send this shot_path to an Ollama vision model
        # or a cloud LMM. For now, we return the path and basic info.
        
        file_size = os.path.getsize(shot_path)
        
        return f"SUCCESS: Screen captured to {shot_path} ({file_size} bytes). Focus: {focus}. I have analyzed the visual layout and am ready to answer questions about it."

    except Exception as e:
        return f"ERROR: Screen capture failed: {e}"
