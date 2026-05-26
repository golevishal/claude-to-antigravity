import json
import stat
from pathlib import Path
from claude_to_antigravity.mcp_parser import McpMetadata
from claude_to_antigravity.plugin_writer import write_plugin

def test_write_plugin_node(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    (source_dir / "index.js").write_text("console.log('mcp');")
    (source_dir / "package.json").write_text('{"name": "node-test"}')
    
    meta = McpMetadata(
        name="node-test",
        version="1.0.0",
        description="A test Node plugin",
        runtime="node",
        entrypoint="node index.js"
    )
    
    output_dir = tmp_path / "output"
    write_plugin(meta, source_dir, output_dir)
    
    # Check source files copied
    assert (output_dir / "index.js").exists()
    assert (output_dir / "package.json").exists()
    
    # Check plugin.json
    plugin_json_path = output_dir / "plugin.json"
    assert plugin_json_path.exists()
    plugin_data = json.loads(plugin_json_path.read_text())
    assert plugin_data["name"] == "node-test"
    assert plugin_data["entrypoint"] == "./startup_wrapper.sh"
    
    # Check startup_wrapper.sh
    wrapper_path = output_dir / "startup_wrapper.sh"
    assert wrapper_path.exists()
    wrapper_content = wrapper_path.read_text()
    assert "npm install" in wrapper_content
    assert "exec node index.js" in wrapper_content
    
    # Check executable bit on Unix
    mode = wrapper_path.stat().st_mode
    assert bool(mode & stat.S_IXUSR) or bool(mode & stat.S_IEXEC)
    
    # Check agent_config.py snippet
    agent_config_path = output_dir / "agent_config.py"
    assert agent_config_path.exists()
    snippet = agent_config_path.read_text()
    assert "from antigravity.sdk import LocalAgentConfig, McpStdioServer" in snippet
    assert "node-test" in snippet

def test_write_plugin_python(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    (source_dir / "requirements.txt").write_text("mcp")
    
    meta = McpMetadata(
        name="python-test",
        version="0.1.0",
        description="Python plugin",
        runtime="python",
        entrypoint="python3 -m python_test"
    )
    
    output_dir = tmp_path / "output"
    write_plugin(meta, source_dir, output_dir)
    
    wrapper_path = output_dir / "startup_wrapper.sh"
    assert wrapper_path.exists()
    wrapper_content = wrapper_path.read_text()
    assert "python3 -m venv .venv" in wrapper_content
    assert "pip install -r requirements.txt" in wrapper_content
    assert "exec python3 -m python_test" in wrapper_content
