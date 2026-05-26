import shutil
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Generator
import git

@dataclass
class ResolvedSource:
    path: Path
    origin_url: Optional[str]
    commit_hash: Optional[str]
    is_remote: bool
    is_git: bool

def check_git_installed() -> None:
    """Verifies that the git binary is available in the system PATH.
    
    Raises:
        RuntimeError: If git is not installed or not in PATH.
    """
    if not shutil.which("git"):
        raise RuntimeError(
            "Git binary not found on this system. "
            "Please install git (e.g. using 'brew install git' or via your system package manager) "
            "and ensure it is available in your PATH."
        )

def is_git_url(source: str) -> bool:
    """Determines if the source string represents a remote Git repository URL."""
    source_lower = source.lower()
    return (
        source_lower.startswith("http://")
        or source_lower.startswith("https://")
        or source_lower.startswith("git@")
        or source_lower.startswith("ssh://")
        or source_lower.endswith(".git")
    )

@contextmanager
def resolve_source(source: str) -> Generator[ResolvedSource, None, None]:
    """Resolves the given source to a local directory path.
    
    If the source is a remote Git URL, it clones it to a temporary directory
    which is cleaned up when the context manager exits.
    
    Args:
        source: A local path or Git repository URL.
        
    Yields:
        A ResolvedSource containing the local Path and associated metadata.
        
    Raises:
        RuntimeError: If cloning fails or git is not installed.
        FileNotFoundError: If a local source path does not exist.
        ValueError: If a local path is not a directory.
    """
    if is_git_url(source):
        check_git_installed()
        temp_dir = tempfile.mkdtemp(prefix="claude_to_antigravity_")
        try:
            try:
                repo = git.Repo.clone_from(source, temp_dir)
            except git.exc.GitCommandError as e:
                raise RuntimeError(
                    f"Failed to clone git repository '{source}': {e.stderr or str(e)}"
                ) from e
            
            try:
                commit_hash = repo.head.commit.hexsha
            except Exception:
                commit_hash = None
                
            yield ResolvedSource(
                path=Path(temp_dir),
                origin_url=source,
                commit_hash=commit_hash,
                is_remote=True,
                is_git=True
            )
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
    else:
        path = Path(source).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Local source path does not exist: {source}")
        if not path.is_dir():
            raise ValueError(f"Local source path must be a directory: {source}")
            
        origin_url = None
        commit_hash = None
        is_git = False
        
        try:
            repo = git.Repo(path, search_parent_directories=True)
            is_git = True
            try:
                commit_hash = repo.head.commit.hexsha
            except Exception:
                pass
            try:
                origin_url = repo.remote("origin").url
            except (ValueError, IndexError):
                pass
        except (git.exc.InvalidGitRepositoryError, git.exc.NoSuchPathError):
            pass
            
        yield ResolvedSource(
            path=path,
            origin_url=origin_url,
            commit_hash=commit_hash,
            is_remote=False,
            is_git=is_git
        )
