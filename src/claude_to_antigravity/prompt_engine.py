from pathlib import Path
from typing import List, Tuple, Optional
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

from claude_to_antigravity.llm_client import LLMProvider, SkillExtraction

console = Console()

def get_prompt_files(dir_path: Path) -> List[Path]:
    """Scans the directory for prompt-relevant text files.
    
    Excludes typical software/tooling files, node_modules, and git directories.
    """
    exclude_dirs = {
        ".git", "node_modules", "build", "dist", 
        "__pycache__", ".venv", "venv", "tests", "test"
    }
    exclude_files = {
        "package-lock.json", "yarn.lock", "pnpm-lock.yaml", 
        "poetry.lock", "pyproject.toml", "requirements.txt",
        "LICENSE", "LICENCE", "COPYING"
    }
    
    prompt_files = []
    
    # Iterate over all items in the directory recursively
    for path in dir_path.rglob("*"):
        # Check if any parent directory is in exclude_dirs relative to dir_path
        try:
            rel_parts = path.relative_to(dir_path).parts
            if any(part in exclude_dirs for part in rel_parts):
                continue
        except ValueError:
            continue
            
        if path.is_file():
            if path.name in exclude_files:
                continue
            # Include markdown, plaintext, and common Claude/Cursor configurations
            if path.suffix.lower() in (".md", ".txt") or path.name in (".cursorrules", ".claudeproj"):
                prompt_files.append(path)
                
    # Sort for deterministic processing
    prompt_files.sort()
    return prompt_files

def estimate_tokens(text: str) -> int:
    """Estimates the token count based on a simple character-count heuristic (chars / 4)."""
    return max(1, len(text) // 4)

def run_dry_run_estimation(dir_path: Path, prompt_files: List[Path]) -> None:
    """Displays a detailed per-file token estimation table to the user."""
    table = Table(title="Prompt Files & Token Estimates (Dry Run)")
    table.add_column("File Path", style="cyan")
    table.add_column("Size (chars)", justify="right", style="green")
    table.add_column("Est. Tokens", justify="right", style="bold yellow")
    
    total_chars = 0
    total_tokens = 0
    
    for file_path in prompt_files:
        try:
            rel_path = file_path.relative_to(dir_path)
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            chars = len(content)
            tokens = estimate_tokens(content)
            
            table.add_row(str(rel_path), f"{chars:,}", f"{tokens:,}")
            total_chars += chars
            total_tokens += tokens
        except Exception as e:
            table.add_row(str(file_path), "Error", "Error")
            
    console.print(table)
    console.print(f"[bold]Total Files Scanned:[/bold] {len(prompt_files)}")
    console.print(f"[bold]Aggregate Total Size:[/bold] {total_chars:,} chars (~{total_tokens:,} tokens)")

def extract_skill_from_sources(
    dir_path: Path, 
    provider: LLMProvider, 
    provider_name: str,
    dry_run: bool = False
) -> Optional[SkillExtraction]:
    """Processes source files and extracts a structured SkillExtraction model.
    
    In dry-run mode, estimates token counts and displays file details without calling the LLM.
    """
    prompt_files = get_prompt_files(dir_path)
    
    if not prompt_files:
        raise ValueError(f"No prompt-relevant files (.md, .txt, .cursorrules, .claudeproj) found in: {dir_path}")
        
    if dry_run:
        run_dry_run_estimation(dir_path, prompt_files)
        return None
        
    # Compile prompt file contents into a structured combined prompt
    combined_content = []
    for file_path in prompt_files:
        try:
            rel_path = file_path.relative_to(dir_path)
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            combined_content.append(f"--- START FILE: {rel_path} ---\n{content}\n--- END FILE: {rel_path} ---")
        except Exception:
            pass
            
    user_content = "\n\n".join(combined_content)
    
    # Check if the combined context is extremely large
    estimated_total_tokens = estimate_tokens(user_content)
    if estimated_total_tokens > 200000:
        console.print(
            f"[bold yellow]Warning:[/bold yellow] Context size is very large (~{estimated_total_tokens:,} tokens). "
            "This may exceed model limits or result in high latency/costs."
        )
        
    # Invoke LLM with spinner feedback
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True
    ) as progress:
        task = progress.add_task(
            description=f"Invoking {provider_name.capitalize()} for structured skill extraction...", 
            total=None
        )
        skill_data = provider.extract_skill(user_content)
        
    return skill_data
