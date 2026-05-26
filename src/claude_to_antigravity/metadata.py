import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional, Any, Dict

@dataclass
class Metadata:
    source_type: str        # "git" or "local"
    source_origin: Optional[str]
    commit_hash: Optional[str]
    conversion_date: str
    cli_args: Dict[str, Any]

def write_metadata(output_dir: Path, metadata: Metadata) -> None:
    """Writes the conversion metadata lockfile to the output directory."""
    path = output_dir / ".metadata.json"
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(metadata), f, indent=2)
    except Exception:
        pass

def read_metadata(output_dir: Path) -> Optional[Metadata]:
    """Reads and parses the conversion metadata lockfile from the output directory."""
    path = output_dir / ".metadata.json"
    if not path.is_file():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return Metadata(
            source_type=data.get("source_type", "local"),
            source_origin=data.get("source_origin"),
            commit_hash=data.get("commit_hash"),
            conversion_date=data.get("conversion_date", ""),
            cli_args=data.get("cli_args", {})
        )
    except Exception:
        return None
