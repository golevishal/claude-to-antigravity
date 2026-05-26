import json
import re
from dataclasses import dataclass
from pathlib import Path
# Wait! In our requirements.txt and dependencies we installed click, pydantic, gitpython, requests, rich.
# And pip output showed it installed `tomli>=1`. So we can import tomli if Python < 3.11!
try:
    import tomllib
except ImportError:
    import tomli as tomllib

@dataclass
class McpMetadata:
    name: str
    version: str
    description: str
    runtime: str      # "node", "python", "uv"
    entrypoint: str   # Launch script or command

def parse_mcp_metadata(dir_path: Path) -> McpMetadata:
    """Parses a directory to detect the MCP runtime type and extract metadata."""
    # 1. Node.js check
    pkg_json_path = dir_path / "package.json"
    if pkg_json_path.is_file():
        try:
            with open(pkg_json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            name = data.get("name", dir_path.name)
            version = data.get("version", "0.1.0")
            description = data.get("description", "Node MCP Server")
            
            # Determine Node entrypoint
            # Check main field or scripts start
            main_file = data.get("main", "")
            scripts = data.get("scripts", {})
            
            if "start" in scripts:
                entrypoint = "npm start"
            elif main_file:
                # If it's a TS file in main, it needs node dist/build execution
                if main_file.endswith(".ts"):
                    entrypoint = f"node {main_file.replace('.ts', '.js')}"
                else:
                    entrypoint = f"node {main_file}"
            else:
                entrypoint = "node dist/index.js"
                
            return McpMetadata(
                name=name,
                version=version,
                description=description,
                runtime="node",
                entrypoint=entrypoint
            )
        except Exception:
            pass
            
    # 2. Python / uv checks
    pyproject_toml_path = dir_path / "pyproject.toml"
    if pyproject_toml_path.is_file():
        try:
            with open(pyproject_toml_path, "rb") as f:
                data = tomllib.load(f)
            
            project_data = data.get("project", {})
            name = project_data.get("name", dir_path.name)
            version = project_data.get("version", "0.1.0")
            description = project_data.get("description", "Python MCP Server")
            
            # Check for uv project scripts or python module
            scripts = project_data.get("scripts", {})
            if scripts:
                # Use the first command
                script_name = list(scripts.keys())[0]
                entrypoint = f"uv run {script_name}"
            else:
                # Fallback run as python module using project name
                module_name = name.replace("-", "_")
                entrypoint = f"uv run -m {module_name}"
                
            return McpMetadata(
                name=name,
                version=version,
                description=description,
                runtime="uv",
                entrypoint=entrypoint
            )
        except Exception:
            pass
            
    # 3. Pip / venv python check
    setup_py = dir_path / "setup.py"
    req_txt = dir_path / "requirements.txt"
    if setup_py.is_file() or req_txt.is_file():
        name = dir_path.name
        description = "Python MCP Server"
        
        # Check setup.py for project name
        if setup_py.is_file():
            try:
                content = setup_py.read_text(encoding="utf-8", errors="ignore")
                match = re.search(r'name\s*=\s*[\'"]([^\'"]+)[\'"]', content)
                if match:
                    name = match.group(1)
            except Exception:
                pass
                
        module_name = name.replace("-", "_")
        # Default entrypoint for standard python venv
        entrypoint = f"python3 -m {module_name}"
        
        return McpMetadata(
            name=name,
            version=version if 'version' in locals() else "0.1.0",
            description=description,
            runtime="python",
            entrypoint=entrypoint
        )
        
    # Default fallback
    return McpMetadata(
        name=dir_path.name,
        version="0.1.0",
        description="MCP Server",
        runtime="node",
        entrypoint="node dist/index.js"
    )
