import pytest
from pathlib import Path
from claude_to_antigravity.mcp_parser import parse_mcp_metadata, McpMetadata

def test_parse_mcp_node_npm_start(tmp_path):
    pkg_json = tmp_path / "package.json"
    pkg_json.write_text('{"name": "test-node-mcp", "version": "1.2.3", "scripts": {"start": "node index.js"}}')
    
    meta = parse_mcp_metadata(tmp_path)
    assert meta.name == "test-node-mcp"
    assert meta.version == "1.2.3"
    assert meta.runtime == "node"
    assert meta.entrypoint == "npm start"

def test_parse_mcp_node_main_file(tmp_path):
    pkg_json = tmp_path / "package.json"
    pkg_json.write_text('{"name": "node-main", "main": "dist/index.js"}')
    
    meta = parse_mcp_metadata(tmp_path)
    assert meta.name == "node-main"
    assert meta.runtime == "node"
    assert meta.entrypoint == "node dist/index.js"

def test_parse_mcp_uv_project(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text("""
[project]
name = "uv-project"
version = "0.2.0"
description = "A uv project"
dependencies = ["mcp"]
""")
    meta = parse_mcp_metadata(tmp_path)
    assert meta.name == "uv-project"
    assert meta.version == "0.2.0"
    assert meta.runtime == "uv"
    assert meta.entrypoint == "uv run -m uv_project"

def test_parse_mcp_python_venv(tmp_path):
    req_txt = tmp_path / "requirements.txt"
    req_txt.write_text("mcp>=0.1.0")
    
    meta = parse_mcp_metadata(tmp_path)
    assert meta.name == tmp_path.name
    assert meta.runtime == "python"
    assert meta.entrypoint == f"python3 -m {tmp_path.name.replace('-', '_')}"
