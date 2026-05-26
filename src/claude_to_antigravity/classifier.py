import sys
from pathlib import Path
import click
from rich.console import Console

console = Console()

def classify_source(dir_path: Path) -> str:
    """Classifies a directory source as 'mcp', 'prompt', or 'ambiguous'.
    
    Heuristics:
    - MCP: Contains package.json (with `@modelcontextprotocol` or `mcp`), pyproject.toml
      (with `mcp`), requirements.txt (with `mcp`), or python files importing `mcp`.
    - Prompt: Contains .cursorrules, .claudeproj, or multiple markdown files, but no
      code files or build/packaging files.
    - Ambiguous: Contains both, or contains neither clearly.
    """
    has_mcp = False
    has_prompt = False
    
    # 1. Check for MCP configurations
    pkg_json_path = dir_path / "package.json"
    if pkg_json_path.is_file():
        try:
            content = pkg_json_path.read_text(encoding="utf-8", errors="ignore")
            if "mcp" in content or "@modelcontextprotocol" in content:
                has_mcp = True
        except Exception:
            pass
            
    pyproject_toml = dir_path / "pyproject.toml"
    if pyproject_toml.is_file():
        try:
            content = pyproject_toml.read_text(encoding="utf-8", errors="ignore")
            if "mcp" in content:
                has_mcp = True
        except Exception:
            pass
            
    req_txt = dir_path / "requirements.txt"
    if req_txt.is_file():
        try:
            content = req_txt.read_text(encoding="utf-8", errors="ignore")
            if "mcp" in content:
                has_mcp = True
        except Exception:
            pass
            
    # Scan python source files for mcp imports
    for p in dir_path.rglob("*.py"):
        if any(part in (".venv", "venv", "node_modules", ".git") for part in p.parts):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
            if "import mcp" in text or "from mcp " in text or "McpServer" in text:
                has_mcp = True
                break
        except Exception:
            pass

    # 2. Check for Prompt characteristics
    if (dir_path / ".cursorrules").is_file() or (dir_path / ".claudeproj").is_file():
        has_prompt = True
        
    # Check for markdown files (excluding typical README.md and LICENSE.md)
    md_files = []
    for p in dir_path.rglob("*.md"):
        if any(part in (".venv", "venv", "node_modules", ".git") for part in p.parts):
            continue
        if p.name.lower() not in ("readme.md", "license.md", "copying.md"):
            md_files.append(p)
            
    if md_files:
        has_prompt = True
        
    # Check if there are code source files present
    has_code = False
    for p in dir_path.rglob("*"):
        if any(part in (".venv", "venv", "node_modules", ".git") for part in p.parts):
            continue
        if p.is_file() and p.suffix.lower() in (".ts", ".js", ".py", ".go", ".rs", ".java", ".c", ".cpp"):
            has_code = True
            break
            
    # If there is no code or dependency files, and at least a README, it is likely a prompt repo
    if not has_code and not has_mcp and (dir_path / "README.md").is_file():
        has_prompt = True

    # 3. Classify based on flags
    if has_mcp and has_prompt:
        return "ambiguous"
    elif has_mcp:
        return "mcp"
    else:
        return "prompt"

def resolve_classification(classification: str, bypass_yes: bool = False) -> str:
    """Resolves the classification.
    
    If ambiguous, prompts the user interactively (if in a TTY). If in a headless TTY,
    fails unless bypass_yes is True.
    """
    if classification != "ambiguous":
        return classification
        
    is_tty = sys.stdout.isatty() and sys.stdin.isatty()
    
    if not is_tty:
        if bypass_yes:
            console.print("[yellow]Warning: Source classification is ambiguous. Headless bypass '--yes' active. Defaulting to 'prompt'.[/yellow]")
            return "prompt"
        else:
            raise RuntimeError(
                "Source classification is ambiguous (contains both MCP server and prompt characteristics) "
                "and execution is in a non-interactive/headless environment.\n"
                "Please run with the '--yes' (-y) flag to bypass, or clean the source directory."
            )
            
    # Interactive TTY prompt
    console.print("\n[bold yellow]Attention:[/bold yellow] The source directory contains characteristics of both an MCP server and standard prompt instructions.")
    choice = click.prompt(
        "Please select the target pipeline",
        type=click.Choice(["mcp", "prompt"]),
        default="prompt"
    )
    return choice
