import pytest
from pathlib import Path
from claude_to_antigravity.llm_client import SkillExtraction, ExampleItem, ReferenceItem
from claude_to_antigravity.skill_writer import (
    safe_filename,
    serialize_frontmatter,
    write_skill
)

def test_safe_filename():
    assert safe_filename("React Hooks Guide") == "react-hooks-guide.txt"
    assert safe_filename("Python 3.10 Code Examples", ".py") == "python-3.10-code-examples.py"
    assert safe_filename("!!Super Special Title!!", ".md") == "super-special-title.md"
    # Ensure it handles dots in names
    assert safe_filename("app.config.ts") == "app.config.ts"
    # Fallback name
    assert safe_filename("!!!") == "untitled.txt"

def test_serialize_frontmatter():
    name = "react-skill"
    desc = "A simple react skill"
    instructions = "1. Use functional components.\n2. Use hooks."
    
    frontmatter = serialize_frontmatter(name, desc, instructions)
    
    expected = (
        "---\n"
        'name: "react-skill"\n'
        'description: "A simple react skill"\n'
        "system_instructions: |\n"
        "  1. Use functional components.\n"
        "  2. Use hooks.\n"
        "---\n"
    )
    assert frontmatter == expected

def test_write_skill(tmp_path):
    skill = SkillExtraction(
        name="test-skill",
        description="This is a test description",
        system_instructions="Rule 1: Be helpful.\nRule 2: Be precise.",
        examples=[
            ExampleItem(
                title="Example 1",
                code_content="print('hello')",
                language="python",
                filename=None # Generated
            ),
            ExampleItem(
                title="Example 2",
                code_content="console.log('world')",
                language="typescript",
                filename="log.ts" # Explicit
            )
        ],
        references=[
            ReferenceItem(
                title="Reference Sheet",
                content="API references details."
            )
        ]
    )
    
    write_skill(skill, tmp_path)
    
    # 1. Check SKILL.md
    skill_md = tmp_path / "SKILL.md"
    assert skill_md.exists()
    content = skill_md.read_text(encoding="utf-8")
    
    # Verify YAML frontmatter block literal exists
    assert "system_instructions: |" in content
    assert "  Rule 1: Be helpful." in content
    assert "  Rule 2: Be precise." in content
    # Verify Markdown body exists
    assert "# test-skill" in content
    assert "## System Instructions" in content
    
    # 2. Check examples/
    examples_dir = tmp_path / "examples"
    assert examples_dir.exists()
    assert (examples_dir / "example-1.py").exists()
    assert (examples_dir / "log.ts").exists()
    assert (examples_dir / "example-1.py").read_text() == "print('hello')"
    assert (examples_dir / "log.ts").read_text() == "console.log('world')"
    
    # 3. Check references/
    references_dir = tmp_path / "references"
    assert references_dir.exists()
    ref_file = references_dir / "reference-sheet.md"
    assert ref_file.exists()
    assert "# Reference Sheet" in ref_file.read_text()
