import re
from pathlib import Path
from claude_to_antigravity.llm_client import SkillExtraction

def safe_filename(title: str, default_ext: str = ".txt") -> str:
    """Sanitizes a title to generate a safe, Unix-friendly filename."""
    name = title.lower().strip()
    # Remove special characters except dots, underscores, dashes, and spaces
    name = re.sub(r'[^a-z0-9\._\- ]', '', name)
    # Replace spaces with hyphens
    name = re.sub(r'\s+', '-', name)
    # Avoid empty filenames
    if not name or name == default_ext:
        name = "untitled"
    # Check if the filename already ends with a standard 1-4 character extension
    has_extension = False
    parts = name.rsplit('.', 1)
    if len(parts) > 1 and 1 <= len(parts[1]) <= 4 and parts[1].isalnum():
        if parts[0]:
            has_extension = True
            
    if not has_extension:
        name += default_ext
    return name

def serialize_frontmatter(name: str, description: str, system_instructions: str) -> str:
    """Serializes skill metadata to YAML frontmatter using block literal style for instructions."""
    # Indent every line of system_instructions by 2 spaces to conform to YAML literal block formatting
    lines = system_instructions.splitlines()
    indented_instructions = "\n".join("  " + line for line in lines)
    if not indented_instructions.endswith("\n") and indented_instructions:
        indented_instructions += "\n"
        
    escaped_name = name.replace('"', '\\"')
    escaped_desc = description.replace('"', '\\"')
    
    frontmatter = (
        "---\n"
        f"name: \"{escaped_name}\"\n"
        f"description: \"{escaped_desc}\"\n"
        "system_instructions: |\n"
        f"{indented_instructions}"
        "---\n"
    )
    return frontmatter

def write_skill(skill: SkillExtraction, output_dir: Path) -> None:
    """Writes the extracted skill schema to the target output directory.
    
    Generates SKILL.md, and optionally populates examples/ and references/ directories.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. Generate and write SKILL.md
    frontmatter = serialize_frontmatter(skill.name, skill.description, skill.system_instructions)
    markdown_body = (
        f"# {skill.name}\n\n"
        f"{skill.description}\n\n"
        "## System Instructions\n\n"
        f"{skill.system_instructions}\n"
    )
    
    skill_md_path = output_dir / "SKILL.md"
    skill_md_path.write_text(frontmatter + "\n" + markdown_body, encoding="utf-8")
    
    # 2. Write examples/ if populated
    if skill.examples:
        examples_dir = output_dir / "examples"
        examples_dir.mkdir(parents=True, exist_ok=True)
        
        for item in skill.examples:
            # Resolve file extension based on language metadata
            lang_ext = f".{item.language.lower()}" if item.language else ".txt"
            # Normalize extension names if needed
            if lang_ext == ".typescript":
                lang_ext = ".ts"
            elif lang_ext == ".javascript":
                lang_ext = ".js"
            elif lang_ext == ".python":
                lang_ext = ".py"
            elif lang_ext == ".shell" or lang_ext == ".bash" or lang_ext == ".sh":
                lang_ext = ".sh"
                
            filename = item.filename
            if not filename:
                filename = safe_filename(item.title, lang_ext)
            else:
                # Ensure the filename is relative and doesn't escape directory
                filename = Path(filename).name
                
            example_path = examples_dir / filename
            example_path.write_text(item.code_content, encoding="utf-8")
            
    # 3. Write references/ if populated
    if skill.references:
        references_dir = output_dir / "references"
        references_dir.mkdir(parents=True, exist_ok=True)
        
        for item in skill.references:
            filename = safe_filename(item.title, ".md")
            ref_path = references_dir / filename
            
            # Formulate markdown file with title header
            ref_content = f"# {item.title}\n\n{item.content}\n"
            ref_path.write_text(ref_content, encoding="utf-8")
