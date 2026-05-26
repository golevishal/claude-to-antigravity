import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from claude_to_antigravity.prompt_engine import (
    get_prompt_files,
    estimate_tokens,
    run_dry_run_estimation,
    extract_skill_from_sources
)

def test_get_prompt_files(tmp_path):
    # Setup test workspace structure
    (tmp_path / "README.md").write_text("prompt content")
    (tmp_path / "instructions.txt").write_text("instructions content")
    (tmp_path / ".cursorrules").write_text("cursorrules content")
    
    # Exclude files
    (tmp_path / "package-lock.json").write_text("lockfile")
    (tmp_path / "pyproject.toml").write_text("toml")
    (tmp_path / "LICENSE").write_text("license")
    
    # Exclude directories
    node_dir = tmp_path / "node_modules"
    node_dir.mkdir()
    (node_dir / "helper.md").write_text("npm guide")
    
    venv_dir = tmp_path / ".venv"
    venv_dir.mkdir()
    (venv_dir / "lib.txt").write_text("library content")
    
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "source.py").write_text("print('hello')") # Not prompt suffix
    (src_dir / "nested_prompt.md").write_text("nested prompt content")
    
    files = get_prompt_files(tmp_path)
    
    # Should resolve to relative suffixes
    rel_files = [f.relative_to(tmp_path) for f in files]
    
    assert Path("README.md") in rel_files
    assert Path("instructions.txt") in rel_files
    assert Path(".cursorrules") in rel_files
    assert Path("src/nested_prompt.md") in rel_files
    
    # Excludes should not be present
    assert Path("package-lock.json") not in rel_files
    assert Path("pyproject.toml") not in rel_files
    assert Path("LICENSE") not in rel_files
    assert Path("node_modules/helper.md") not in rel_files
    assert Path(".venv/lib.txt") not in rel_files
    assert Path("src/source.py") not in rel_files

def test_estimate_tokens():
    # 4 characters = 1 token heuristic
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcdefgh") == 2
    assert estimate_tokens("") == 1 # Minimum of 1 token

@patch("claude_to_antigravity.prompt_engine.console.print")
def test_run_dry_run_estimation(mock_print, tmp_path):
    f1 = tmp_path / "prompt1.md"
    f1.write_text("hello world") # 11 chars
    f2 = tmp_path / "prompt2.txt"
    f2.write_text("python rule") # 11 chars
    
    run_dry_run_estimation(tmp_path, [f1, f2])
    
    # Verify print was invoked
    mock_print.assert_called()
    
    # Check that aggregate total sum logic ran (22 chars total)
    called_args = [call[0][0] for call in mock_print.call_args_list if len(call[0]) > 0]
    aggregate_string_exists = any("Aggregate Total Size:" in str(arg) for arg in called_args)
    assert aggregate_string_exists

def test_extract_skill_from_sources_empty(tmp_path):
    with pytest.raises(ValueError):
        extract_skill_from_sources(tmp_path, MagicMock(), "gemini", dry_run=False)

@patch("claude_to_antigravity.prompt_engine.run_dry_run_estimation")
def test_extract_skill_from_sources_dry_run(mock_dry_run, tmp_path):
    (tmp_path / "prompt.md").write_text("hello")
    result = extract_skill_from_sources(tmp_path, MagicMock(), "gemini", dry_run=True)
    assert result is None
    mock_dry_run.assert_called_once()
