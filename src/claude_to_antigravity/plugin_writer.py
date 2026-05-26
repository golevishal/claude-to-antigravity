import json
import stat
from pathlib import Path
import shutil
from claude_to_antigravity.mcp_parser import McpMetadata

def write_plugin(metadata: McpMetadata, source_dir: Path, output_dir: Path) -> None:
    """Writes the converted MCP server structure to the output directory as an Antigravity plugin.
    
    Copies source files, generates plugin.json, startup_wrapper.sh, and agent_config.py.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. Copy source files to the output directory
    # Skip temporary files, git directories, and node_modules
    exclude_patterns = {
        ".git", "node_modules", ".venv", "venv", 
        "__pycache__", "build", "dist"
    }
    
    for item in source_dir.iterdir():
        if item.name in exclude_patterns:
            continue
        dest_path = output_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dest_path, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dest_path)
            
    # 2. Generate plugin.json
    plugin_data = {
        "name": metadata.name,
        "version": metadata.version,
        "description": metadata.description,
        "entrypoint": "./startup_wrapper.sh"
    }
    with open(output_dir / "plugin.json", "w", encoding="utf-8") as f:
        json.dump(plugin_data, f, indent=2)
        
    # 3. Generate startup_wrapper.sh
    wrapper_path = output_dir / "startup_wrapper.sh"
    
    if metadata.runtime == "node":
        wrapper_content = f"""#!/bin/bash
# Startup wrapper for Node.js MCP server: {metadata.name}
set -e

# Ensure node modules are installed
if [ ! -d "node_modules" ]; then
  echo "Installing dependencies via npm..."
  npm install
fi

# Build project if typescript config or build script is found
if [ -f "tsconfig.json" ] || grep -q '"build"' package.json 2>/dev/null; then
  echo "Building typescript project..."
  npm run build
fi

echo "Starting server..."
exec {metadata.entrypoint}
"""
    elif metadata.runtime == "uv":
        wrapper_content = f"""#!/bin/bash
# Startup wrapper for uv Python MCP server: {metadata.name}
set -e

echo "Starting server..."
exec {metadata.entrypoint}
"""
    else: # python
        wrapper_content = f"""#!/bin/bash
# Startup wrapper for Python MCP server: {metadata.name}
set -e

# Setup venv if not present
if [ ! -d ".venv" ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  
  if [ -f "requirements.txt" ]; then
    echo "Installing requirements..."
    .venv/bin/pip install -r requirements.txt
  fi
  
  if [ -f "setup.py" ]; then
    echo "Installing setup.py in editable mode..."
    .venv/bin/pip install -e .
  fi
fi

# Run using the virtual environment
source .venv/bin/activate
echo "Starting server..."
exec {metadata.entrypoint}
"""

    wrapper_path.write_text(wrapper_content, encoding="utf-8")
    
    # Make startup_wrapper.sh executable (chmod +x)
    try:
        st = wrapper_path.stat()
        wrapper_path.chmod(st.st_mode | stat.S_IEXEC)
    except Exception:
        pass
        
    # 4. Generate agent_config.py snippet
    snippet = f"""# WARNING: This snippet is illustrative of how to load this MCP server in the Antigravity SDK.
# It is not authoritative and may require adjustment if SDK APIs evolve.
# Please consult the official SDK documentation for details:
# TODO: Replace with official Antigravity SDK documentation URL

from antigravity.sdk import LocalAgentConfig, McpStdioServer

# Define the local MCP Stdio server pointing to the converted plugin wrapper
mcp_server = McpStdioServer(
    command="./startup_wrapper.sh",
    args=[],
    env={{}}
)

# Load into standard agent configuration
agent_config = LocalAgentConfig(
    name="my-agent-with-{metadata.name}",
    description="Loads the {metadata.name} MCP server.",
    mcp_servers=[mcp_server]
)
"""
    (output_dir / "agent_config.py").write_text(snippet, encoding="utf-8")
