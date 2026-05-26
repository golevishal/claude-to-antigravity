import click
import sys
import os
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Tuple
from rich.console import Console

from claude_to_antigravity.input_handler import resolve_source
from claude_to_antigravity.license_scanner import scan_license
from claude_to_antigravity.llm_client import get_llm_provider
from claude_to_antigravity.prompt_engine import extract_skill_from_sources
from claude_to_antigravity.skill_writer import write_skill
from claude_to_antigravity.classifier import classify_source, resolve_classification
from claude_to_antigravity.mcp_parser import parse_mcp_metadata
from claude_to_antigravity.plugin_writer import write_plugin
from claude_to_antigravity.metadata import Metadata, write_metadata, read_metadata

console = Console()

def get_source_name(source: str) -> str:
    """Extracts a clean folder name from a source path or URL."""
    if source == "-":
        return "piped_prompt"
    name = source.rstrip('/')
    if name.endswith('.git'):
        name = name[:-4]
    # Split by slash or backslash
    parts = re.split(r'[\\/]', name)
    # Filter empty parts
    parts = [p for p in parts if p]
    # If it is a git url, we might have something like user:repo
    if parts:
        last_part = parts[-1]
        if ':' in last_part:
            last_part = last_part.split(':')[-1]
        return last_part
    return "converted_resource"

def resolve_output_path(
    output_dir_arg: Optional[str],
    source_name: str,
    resource_type: str = "skills"
) -> Tuple[Path, List[str]]:
    """Resolves output directory cascade.
    
    Returns:
        A tuple of (resolved_path, list_of_warning_logs)
    """
    logs = []
    if output_dir_arg:
        return Path(output_dir_arg).resolve(), logs
        
    antigravity_home = os.environ.get("ANTIGRAVITY_HOME")
    if antigravity_home:
        base_path = Path(antigravity_home).resolve()
    else:
        try:
            base_path = Path.home() / ".antigravity"
        except Exception:
            # Home directory not resolvable
            fallback_path = Path.cwd() / "converted_output" / source_name
            logs.append(f"Home directory not resolvable. Defaulting output to: {fallback_path}")
            return fallback_path, logs
            
    target_dir = base_path / resource_type / source_name
    return target_dir, logs

def ensure_output_directory(path: Path) -> List[str]:
    """Ensures the directory exists. Logs if creating standard antigravity path for the first time."""
    logs = []
    
    antigravity_home = os.environ.get("ANTIGRAVITY_HOME")
    standard_bases = []
    if antigravity_home:
        standard_bases.append(Path(antigravity_home).resolve())
    try:
        standard_bases.append(Path.home() / ".antigravity")
    except Exception:
        pass
        
    is_standard = False
    standard_base_matched = None
    for base in standard_bases:
        try:
            res_base = base.resolve()
            res_path = path.resolve()
            if res_base in res_path.parents or res_base == res_path:
                is_standard = True
                standard_base_matched = res_base
                break
        except Exception:
            pass
            
    if is_standard and standard_base_matched:
        parts_to_create = []
        current = path
        while current and current != standard_base_matched.parent:
            if not current.exists():
                parts_to_create.append(current)
            current = current.parent
            
        for p in reversed(parts_to_create):
            if p == standard_base_matched:
                logs.append(f"Created standard base directory: {p}")
            elif p.parent == standard_base_matched and p.name in ("plugins", "skills"):
                logs.append(f"Created standard '{p.name}' directory: {p}")
                
    path.mkdir(parents=True, exist_ok=True)
    return logs

def check_is_tty() -> bool:
    """Helper to check if the current environment is an interactive TTY."""
    return sys.stdout.isatty() and sys.stdin.isatty()

@click.command()
@click.argument('source', type=str)
@click.option('--output-dir', '-o', type=click.Path(file_okay=False, dir_okay=True), help="Configurable output directory path")
@click.option('--mcp-version', type=str, default="1.0", help="Target MCP protocol schema version")
@click.option('--llm-provider', type=str, default="gemini", help="LLM Provider to use for parsing (gemini, openai, anthropic)")
@click.option('--yes', '-y', is_flag=True, help="Bypass interactive prompts and confirm actions (headless/CI)")
@click.option('--force', is_flag=True, help="Force overwrite of destination files even if git commit is unchanged")
@click.option('--update', is_flag=True, help="Perform complete overwrite only if upstream commit has changed")
@click.option('--dry-run', is_flag=True, help="Dry run prompt parsing, outputting token estimates without active API calls")
def convert(source, output_dir, mcp_version, llm_provider, yes, force, update, dry_run):
    """Convert Claude skills & MCP servers to Google Antigravity format.
    
    SOURCE can be a local directory path, a Git URL (e.g. https://github.com/user/repo), or '-' to read from stdin.
    """
    console.print(f"[bold green]Starting conversion for source:[/bold green] {source}")
    
    # 1. Handle stdin reading
    temp_stdin_dir = None
    resolved_source_path = source
    
    if source == "-":
        console.print("[yellow]Reading prompt content from stdin...[/yellow]")
        try:
            stdin_content = sys.stdin.read()
        except KeyboardInterrupt:
            console.print("[red]Aborted.[/red]")
            sys.exit(1)
            
        temp_stdin_dir = tempfile.mkdtemp(prefix="claude_to_antigravity_stdin_")
        stdin_file = Path(temp_stdin_dir) / "prompt.md"
        stdin_file.write_text(stdin_content, encoding="utf-8")
        resolved_source_path = temp_stdin_dir
        
    # 2. Validate API keys if we are performing an active extraction and need LLM
    api_key_env_map = {
        "gemini": "GEMINI_API_KEY",
        "openai": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY"
    }
    
    provider_name = llm_provider.lower()
    provider_instance = None
    
    try:
        with resolve_source(resolved_source_path) as resolved:
            if source != "-":
                if resolved.is_remote:
                    console.print("[bold green]✓[/bold green] Source cloned successfully")
                    console.print(f"  Remote URL: {resolved.origin_url}")
                    console.print(f"  Commit Hash: {resolved.commit_hash}")
                else:
                    console.print(f"[bold green]✓[/bold green] Source resolved to local directory: {resolved.path}")
                    if resolved.is_git:
                        console.print(f"  Local Git Repo Commit: {resolved.commit_hash}")
            else:
                console.print("[bold green]✓[/bold green] Piped stdin content successfully parsed")
                
            # Perform license scan
            console.print("[yellow]Scanning source license...[/yellow]")
            license_res = scan_license(resolved.path)
            console.print(f"  License Detected: [bold]{license_res.license_type}[/bold]")
            if license_res.file_path:
                console.print(f"  License File: {license_res.file_path.name}")
                
            for warning in license_res.warnings:
                console.print(f"[bold yellow]Warning:[/bold yellow] {warning}")
                
            # If no clear license is detected, prompt for confirmation
            if license_res.license_type in ("None", "Unknown"):
                if not yes:
                    is_tty = check_is_tty()
                    if not is_tty:
                        console.print(
                            f"[bold red]Safety Error:[/bold red] No valid license detected in source (License: {license_res.license_type}).\n"
                            "Default copyright applies, redistribution/use may not be permitted.\n"
                            "Conversion aborted in headless environment. Use the '--yes' (-y) flag to bypass."
                        )
                        sys.exit(1)
                    else:
                        if not click.confirm("No valid license found. Default copyright applies and redistribution/use may not be permitted. Proceed anyway?"):
                            console.print("[red]Conversion aborted by user.[/red]")
                            sys.exit(1)
                
            # Classification
            console.print("[yellow]Classifying source type...[/yellow]")
            raw_classification = classify_source(resolved.path)
            classification = resolve_classification(raw_classification, bypass_yes=yes)
            console.print(f"  Classification: [bold blue]{classification.upper()}[/bold blue]")
            
            # Determine output paths
            source_name = get_source_name(source)
            resource_type = "plugins" if classification == "mcp" else "skills"
            output_path, cascade_logs = resolve_output_path(output_dir, source_name, resource_type)
            
            for log_msg in cascade_logs:
                console.print(f"[bold yellow]Warning:[/bold yellow] {log_msg}")
                
            # Overwrite & Resync logic
            if output_path.exists() and any(output_path.iterdir()):
                meta = read_metadata(output_path)
                if not meta:
                    if not force:
                        console.print(
                            f"[bold red]Safety Error:[/bold red] Output directory '{output_path}' is not empty and "
                            "does not contain a '.metadata.json' lockfile.\n"
                            "To prevent accidental data loss, conversion is aborted. Use the '--force' flag to override."
                        )
                        sys.exit(1)
                    else:
                        console.print(f"[yellow]Forcing destructive overwrite of non-lockfile directory '{output_path}'...[/yellow]")
                else:
                    # Metadata lockfile is present
                    if not force:
                        if update:
                            if resolved.commit_hash and meta.commit_hash:
                                if resolved.commit_hash == meta.commit_hash:
                                    console.print(
                                        f"[bold green]No changes detected.[/bold green] Commit hash '{resolved.commit_hash[:7]}' "
                                        "is unchanged. Skipping conversion."
                                    )
                                    sys.exit(0)
                                else:
                                    console.print(
                                        f"[yellow]Upstream changes detected[/yellow] (previous commit: {meta.commit_hash[:7]} "
                                        f"-> upstream commit: {resolved.commit_hash[:7]}). Performing update..."
                                    )
                            else:
                                console.print("[yellow]Updating target directory from local source...[/yellow]")
                        else:
                            console.print(
                                f"[bold yellow]Warning:[/bold yellow] Output directory '{output_path}' already exists.\n"
                                "Use the '--update' flag to perform a resync check, or the '--force' flag to overwrite."
                            )
                            sys.exit(0)
                    else:
                        console.print(f"[yellow]Forcing destructive overwrite of existing directory '{output_path}'...[/yellow]")
                        
                # Perform destructive overwrite (clean the folder)
                shutil.rmtree(output_path, ignore_errors=True)
                
            # Execute Pipeline
            if classification == "mcp":
                console.print("[yellow]Parsing MCP Server metadata & dependencies...[/yellow]")
                mcp_meta = parse_mcp_metadata(resolved.path)
                console.print(f"  Detected Runtime: [bold]{mcp_meta.runtime}[/bold]")
                console.print(f"  Entrypoint: {mcp_meta.entrypoint}")
                
                if dry_run:
                    console.print("[bold green]✓[/bold green] Dry run analysis for MCP server completed successfully.")
                    return
                    
                dir_creation_logs = ensure_output_directory(output_path)
                for log_msg in dir_creation_logs:
                    console.print(f"[bold blue]Info:[/bold blue] {log_msg}")
                    
                console.print("[yellow]Writing Antigravity plugin structures...[/yellow]")
                write_plugin(mcp_meta, resolved.path, output_path)
                
            else: # classification == "prompt"
                if not dry_run:
                    if provider_name in api_key_env_map:
                        env_var = api_key_env_map[provider_name]
                        if not os.environ.get(env_var):
                            console.print(f"[bold red]Error:[/bold red] Environment variable '{env_var}' is required for LLM provider '{llm_provider}'.")
                            sys.exit(1)
                    try:
                        provider_instance = get_llm_provider(llm_provider)
                    except Exception as e:
                        console.print(f"[bold red]Error initializing provider:[/bold red] {e}")
                        sys.exit(1)
                        
                console.print("[yellow]Analyzing prompt instructions...[/yellow]")
                try:
                    skill_data = extract_skill_from_sources(
                        resolved.path, 
                        provider_instance, 
                        provider_name, 
                        dry_run=dry_run
                    )
                except Exception as e:
                    console.print(f"[bold red]LLM extraction failed:[/bold red] {e}")
                    sys.exit(1)
                    
                if dry_run:
                    console.print("[bold green]✓[/bold green] Dry run analysis completed successfully.")
                    return
                    
                dir_creation_logs = ensure_output_directory(output_path)
                for log_msg in dir_creation_logs:
                    console.print(f"[bold blue]Info:[/bold blue] {log_msg}")
                    
                console.print("[yellow]Writing skill structure to output directory...[/yellow]")
                write_skill(skill_data, output_path)
                
            # Write metadata lockfile
            meta_to_write = Metadata(
                source_type="git" if resolved.is_remote else "local",
                source_origin=resolved.origin_url or str(resolved.path),
                commit_hash=resolved.commit_hash,
                conversion_date=datetime.now().isoformat(),
                cli_args={
                    "mcp_version": mcp_version,
                    "llm_provider": llm_provider,
                    "classification": classification
                }
            )
            write_metadata(output_path, meta_to_write)
            
            console.print(f"[bold green]✓[/bold green] Success! Converted output written to: {output_path}")
            
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)
    finally:
        # Clean up stdin temporary directory
        if temp_stdin_dir:
            shutil.rmtree(temp_stdin_dir, ignore_errors=True)

def main():
    try:
        convert()
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
