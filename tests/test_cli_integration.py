import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from click.testing import CliRunner

from claude_to_antigravity.cli import convert
from claude_to_antigravity.llm_client import SkillExtraction, ExampleItem, ReferenceItem

@pytest.fixture
def cli_runner():
    return CliRunner()

@patch("claude_to_antigravity.cli.get_llm_provider")
@patch.dict("os.environ", {"GEMINI_API_KEY": "mocked_key"})
def test_cli_convert_success(mock_get_provider, cli_runner, tmp_path):
    # Setup mock source directory with prompt files
    source_dir = tmp_path / "source_rules"
    source_dir.mkdir()
    (source_dir / "instructions.md").write_text("# Instructions\nUse typescript.")
    
    # Setup mock LLM response
    mock_provider = MagicMock()
    mock_provider.extract_skill.return_value = SkillExtraction(
        name="typescript-rules",
        description="Strict typescript rules.",
        system_instructions="Rule 1: Always type parameters.",
        examples=[
            ExampleItem(
                title="Typed Func",
                code_content="function add(a: number, b: number): number { return a + b; }",
                language="typescript",
                filename="add.ts"
            )
        ],
        references=[]
    )
    mock_get_provider.return_value = mock_provider
    
    output_dir = tmp_path / "output_skill"
    
    # Run the click CLI command with -y to bypass license check
    result = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir),
        "--llm-provider", "gemini",
        "-y"
    ])
    
    assert result.exit_code == 0
    assert "Success! Converted output written to:" in result.output
    
    # Verify files written
    assert (output_dir / "SKILL.md").exists()
    content = (output_dir / "SKILL.md").read_text(encoding="utf-8")
    assert "typescript-rules" in content
    assert "Rule 1: Always type parameters." in content
    
    # Verify example files
    assert (output_dir / "examples" / "add.ts").exists()
    assert (output_dir / "examples" / "add.ts").read_text() == "function add(a: number, b: number): number { return a + b; }"
    
    # Verify .metadata.json written
    assert (output_dir / ".metadata.json").exists()
    meta = json.loads((output_dir / ".metadata.json").read_text())
    assert meta["source_type"] == "local"
    assert meta["cli_args"]["classification"] == "prompt"

@patch("claude_to_antigravity.cli.get_llm_provider")
@patch.dict("os.environ", {"GEMINI_API_KEY": "mocked_key"})
def test_cli_convert_sparse_ambiguity(mock_get_provider, cli_runner, tmp_path):
    source_dir = tmp_path / "sparse_rules"
    source_dir.mkdir()
    (source_dir / "instructions.md").write_text("Write clean code.")
    
    mock_provider = MagicMock()
    mock_provider.extract_skill.return_value = SkillExtraction(
        name="clean-code-guideline",
        description="Write clean code.",
        system_instructions="Rule: Always write clean code.",
        examples=[],
        references=[]
    )
    mock_get_provider.return_value = mock_provider
    
    output_dir = tmp_path / "output_skill_sparse"
    
    result = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir),
        "--llm-provider", "gemini",
        "-y"
    ])
    
    assert result.exit_code == 0
    assert "Success! Converted output written to:" in result.output
    
    # Verify outputs
    assert (output_dir / "SKILL.md").exists()
    assert not (output_dir / "examples").exists()
    assert not (output_dir / "references").exists()

@patch("claude_to_antigravity.cli.get_llm_provider")
@patch.dict("os.environ", {"GEMINI_API_KEY": "mocked_key"})
def test_cli_convert_missing_api_key(mock_get_provider, cli_runner, tmp_path):
    with patch.dict("os.environ", {}, clear=True):
        source_dir = tmp_path / "source_rules"
        source_dir.mkdir()
        (source_dir / "instructions.md").write_text("# Instructions")
        
        result = cli_runner.invoke(convert, [
            str(source_dir),
            "-o", str(tmp_path / "out"),
            "--llm-provider", "gemini",
            "-y"
        ])
        
        assert result.exit_code == 1
        assert "Environment variable 'GEMINI_API_KEY' is required" in result.output

def test_cli_convert_mcp_node(cli_runner, tmp_path):
    source_dir = tmp_path / "mcp_node_src"
    source_dir.mkdir()
    (source_dir / "package.json").write_text('{"name": "mcp-sqlite", "version": "1.0.0", "dependencies": {"@modelcontextprotocol/sdk": "1.0"}}')
    (source_dir / "index.js").write_text("console.log('sqlite mcp');")
    
    output_dir = tmp_path / "mcp_plugin_out"
    
    result = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir),
        "-y"
    ])
    
    assert result.exit_code == 0
    assert "Success! Converted output written to:" in result.output
    assert (output_dir / "plugin.json").exists()
    assert (output_dir / "startup_wrapper.sh").exists()
    assert (output_dir / "agent_config.py").exists()
    
    meta = json.loads((output_dir / ".metadata.json").read_text())
    assert meta["cli_args"]["classification"] == "mcp"

@patch("sys.stdout.isatty")
@patch("sys.stdin.isatty")
def test_cli_convert_ambiguous_headless_fails(mock_stdin_tty, mock_stdout_tty, cli_runner, tmp_path):
    mock_stdin_tty.return_value = False
    mock_stdout_tty.return_value = False
    
    source_dir = tmp_path / "ambiguous_src"
    source_dir.mkdir()
    (source_dir / "package.json").write_text('{"dependencies": {"@modelcontextprotocol/sdk": "1.0"}}')
    (source_dir / ".cursorrules").write_text("Always check typescript rules")
    
    output_dir = tmp_path / "out"
    
    # Needs a license file to avoid failing at the license check step
    (source_dir / "LICENSE").write_text("MIT License")
    
    result = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir)
    ])
    
    # Should fail in headless mode since it is ambiguous
    assert result.exit_code == 1
    assert "Source classification is ambiguous" in result.output

@patch("sys.stdout.isatty")
@patch("sys.stdin.isatty")
@patch("claude_to_antigravity.cli.get_llm_provider")
@patch.dict("os.environ", {"GEMINI_API_KEY": "mocked_key"})
def test_cli_convert_ambiguous_headless_bypass(mock_get_provider, mock_stdin_tty, mock_stdout_tty, cli_runner, tmp_path):
    mock_stdin_tty.return_value = False
    mock_stdout_tty.return_value = False
    
    source_dir = tmp_path / "ambiguous_src_bypass"
    source_dir.mkdir()
    (source_dir / "package.json").write_text('{"dependencies": {"@modelcontextprotocol/sdk": "1.0"}}')
    (source_dir / ".cursorrules").write_text("Always check typescript rules")
    (source_dir / "LICENSE").write_text("MIT License")
    
    mock_provider = MagicMock()
    mock_provider.extract_skill.return_value = SkillExtraction(
        name="bypass-skill",
        description="Bypassed skill rules",
        system_instructions="Check typescript.",
        examples=[],
        references=[]
    )
    mock_get_provider.return_value = mock_provider
    
    output_dir = tmp_path / "out_bypass"
    
    result = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir),
        "--yes"
    ])
    
    assert result.exit_code == 0
    assert (output_dir / "SKILL.md").exists()

@patch("claude_to_antigravity.cli.get_llm_provider")
@patch.dict("os.environ", {"GEMINI_API_KEY": "mocked_key"})
def test_cli_overwrite_conditions(mock_get_provider, cli_runner, tmp_path):
    source_dir = tmp_path / "rules_src"
    source_dir.mkdir()
    (source_dir / "rules.txt").write_text("Always use strict checks.")
    
    # Setup mock LLM response
    mock_provider = MagicMock()
    mock_provider.extract_skill.return_value = SkillExtraction(
        name="rules",
        description="Strict rules",
        system_instructions="Rule: Always use strict checks.",
        examples=[],
        references=[]
    )
    mock_get_provider.return_value = mock_provider
    
    output_dir = tmp_path / "output_overwrite"
    
    # 1. First run - successful conversion (with -y)
    res1 = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir),
        "-y"
    ])
    assert res1.exit_code == 0
    assert (output_dir / ".metadata.json").exists()
    
    # 2. Second run without --update or --force - should exit gracefully/skip and show warning
    res2 = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir),
        "-y"
    ])
    assert res2.exit_code == 0
    assert "already exists" in res2.output
    
    # 3. Third run with --force - should overwrite
    res3 = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir),
        "--force",
        "-y"
    ])
    assert res3.exit_code == 0
    assert "Forcing destructive overwrite" in res3.output

@patch("claude_to_antigravity.cli.get_llm_provider")
@patch.dict("os.environ", {"GEMINI_API_KEY": "mocked_key"})
def test_cli_piped_stdin(mock_get_provider, cli_runner, tmp_path):
    mock_provider = MagicMock()
    mock_provider.extract_skill.return_value = SkillExtraction(
        name="piped-rules",
        description="Piped rules",
        system_instructions="Rules from stdin.",
        examples=[],
        references=[]
    )
    mock_get_provider.return_value = mock_provider
    
    output_dir = tmp_path / "output_piped"
    
    result = cli_runner.invoke(
        convert,
        ["-", "-o", str(output_dir), "-y"],
        input="Piped stdin content rules"
    )
    
    assert result.exit_code == 0
    assert "Piped stdin content successfully parsed" in result.output
    assert (output_dir / "SKILL.md").exists()

def test_cli_convert_no_license_headless_fails(cli_runner, tmp_path):
    source_dir = tmp_path / "no_license_src"
    source_dir.mkdir()
    (source_dir / "instructions.txt").write_text("No license file here")
    
    output_dir = tmp_path / "out"
    
    # No -y bypass flag -> should fail in headless
    result = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir)
    ])
    
    assert result.exit_code == 1
    assert "No valid license detected" in result.output

@patch("claude_to_antigravity.cli.check_is_tty")
@patch("click.confirm")
@patch("claude_to_antigravity.cli.get_llm_provider")
@patch.dict("os.environ", {"GEMINI_API_KEY": "mocked_key"})
def test_cli_convert_no_license_interactive(mock_get_provider, mock_confirm, mock_is_tty, cli_runner, tmp_path):
    mock_is_tty.return_value = True
    
    source_dir = tmp_path / "no_license_src"
    source_dir.mkdir()
    (source_dir / "instructions.txt").write_text("No license file here")
    
    mock_provider = MagicMock()
    mock_provider.extract_skill.return_value = SkillExtraction(
        name="no-license-skill",
        description="description",
        system_instructions="instructions",
        examples=[],
        references=[]
    )
    mock_get_provider.return_value = mock_provider
    
    output_dir = tmp_path / "out"
    
    # Case 1: User says No to confirmation
    mock_confirm.return_value = False
    result_no = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir)
    ])
    assert result_no.exit_code == 1
    assert "Conversion aborted by user." in result_no.output
    
    # Case 2: User says Yes to confirmation
    mock_confirm.return_value = True
    result_yes = cli_runner.invoke(convert, [
        str(source_dir),
        "-o", str(output_dir)
    ])
    assert result_yes.exit_code == 0
    assert "Success!" in result_yes.output
