import pytest
from pathlib import Path
from claude_to_antigravity.metadata import Metadata, write_metadata, read_metadata

def test_read_write_metadata(tmp_path):
    meta = Metadata(
        source_type="git",
        source_origin="https://github.com/user/repo",
        commit_hash="abc123commit",
        conversion_date="2026-05-25T19:20:55",
        cli_args={"mcp_version": "1.0", "llm_provider": "gemini"}
    )
    
    # Check no metadata when missing
    assert read_metadata(tmp_path) is None
    
    # Write metadata
    write_metadata(tmp_path, meta)
    
    # Read and assert metadata
    loaded = read_metadata(tmp_path)
    assert loaded is not None
    assert loaded.source_type == "git"
    assert loaded.source_origin == "https://github.com/user/repo"
    assert loaded.commit_hash == "abc123commit"
    assert loaded.conversion_date == "2026-05-25T19:20:55"
    assert loaded.cli_args["mcp_version"] == "1.0"
    assert loaded.cli_args["llm_provider"] == "gemini"
