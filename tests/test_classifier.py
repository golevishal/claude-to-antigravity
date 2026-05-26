import pytest
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

from claude_to_antigravity.classifier import (
    classify_source,
    resolve_classification
)

def test_classify_source_mcp_node(tmp_path):
    # Node MCP
    pkg = tmp_path / "package.json"
    pkg.write_text('{"dependencies": {"@modelcontextprotocol/sdk": "^0.1.0"}}')
    assert classify_source(tmp_path) == "mcp"

def test_classify_source_mcp_python(tmp_path):
    # Python MCP
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\ndependencies = ["mcp>=0.1.0"]')
    assert classify_source(tmp_path) == "mcp"

def test_classify_source_prompt(tmp_path):
    # Prompt only
    (tmp_path / ".cursorrules").write_text("rules")
    (tmp_path / "README.md").write_text("readme text")
    assert classify_source(tmp_path) == "prompt"

def test_classify_source_ambiguous(tmp_path):
    # Contains both
    pkg = tmp_path / "package.json"
    pkg.write_text('{"dependencies": {"@modelcontextprotocol/sdk": "^0.1.0"}}')
    (tmp_path / ".cursorrules").write_text("rules")
    assert classify_source(tmp_path) == "ambiguous"

@patch("sys.stdout.isatty")
@patch("sys.stdin.isatty")
def test_resolve_classification_headless_no_bypass(mock_stdin_tty, mock_stdout_tty):
    # Simulated Headless environment
    mock_stdin_tty.return_value = False
    mock_stdout_tty.return_value = False
    
    with pytest.raises(RuntimeError) as excinfo:
        resolve_classification("ambiguous", bypass_yes=False)
    assert "headless environment" in str(excinfo.value)

@patch("sys.stdout.isatty")
@patch("sys.stdin.isatty")
def test_resolve_classification_headless_with_bypass(mock_stdin_tty, mock_stdout_tty):
    mock_stdin_tty.return_value = False
    mock_stdout_tty.return_value = False
    
    # Should fallback to prompt with warning
    assert resolve_classification("ambiguous", bypass_yes=True) == "prompt"

@patch("sys.stdout.isatty")
@patch("sys.stdin.isatty")
@patch("click.prompt")
def test_resolve_classification_interactive(mock_click_prompt, mock_stdin_tty, mock_stdout_tty):
    mock_stdin_tty.return_value = True
    mock_stdout_tty.return_value = True
    mock_click_prompt.return_value = "mcp"
    
    assert resolve_classification("ambiguous", bypass_yes=False) == "mcp"
    mock_click_prompt.assert_called_once()
