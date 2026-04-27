"""
Aria Skill: File Organizer
Scans a directory and organizes files by type into subfolders.
"""
import os
import shutil
from pathlib import Path

MANIFEST = {
    "name": "file_organizer",
    "description": "Organize all files in a directory into subfolders by type (Images, Documents, Code, etc.).",
    "args": {
        "path": "str — the directory to organize (default: Desktop)",
        "dry_run": "bool — if true, just preview changes without moving files (default: true)"
    }
}

CATEGORIES = {
    "Images":     {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".ico", ".tiff"},
    "Documents":  {".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".xlsx", ".xls", ".csv", ".pptx"},
    "Code":       {".py", ".js", ".ts", ".tsx", ".jsx", ".rs", ".go", ".java", ".c", ".cpp", ".h", ".html", ".css", ".json", ".yaml", ".toml"},
    "Audio":      {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"},
    "Video":      {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm"},
    "Archives":   {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"},
    "Executables":{".exe", ".msi", ".bat", ".sh", ".cmd"},
}

def categorize(ext: str) -> str:
    ext = ext.lower()
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return "Other"

def run(args: dict, context=None) -> str:
    path_str = args.get("path", str(Path.home() / "Desktop"))
    dry_run = str(args.get("dry_run", "true")).lower() != "false"
    
    target = Path(path_str).expanduser()
    if not target.exists() or not target.is_dir():
        return f"ERROR: Directory not found: {path_str}"
    
    files = [f for f in target.iterdir() if f.is_file()]
    if not files:
        return f"Directory '{target}' is already empty or has no files."
    
    plan = {}
    for f in files:
        cat = categorize(f.suffix)
        plan.setdefault(cat, []).append(f.name)
    
    if dry_run:
        lines = [f"DRY RUN -- Would organize {len(files)} files in '{target}':\n"]
        for cat, names in sorted(plan.items()):
            lines.append(f"  [{cat}/] <- {len(names)} files: {', '.join(names[:3])}{'...' if len(names) > 3 else ''}")
        lines.append("\nTo apply, call with dry_run: false")
        return "\n".join(lines)
    
    moved = 0
    errors = []
    for f in files:
        cat = categorize(f.suffix)
        dest_dir = target / cat
        dest_dir.mkdir(exist_ok=True)
        try:
            shutil.move(str(f), str(dest_dir / f.name))
            moved += 1
        except Exception as e:
            errors.append(f"{f.name}: {e}")
    
    result = f"SUCCESS: Moved {moved}/{len(files)} files into category subfolders."
    if errors:
        result += f"\nErrors: {'; '.join(errors[:3])}"
    return result
