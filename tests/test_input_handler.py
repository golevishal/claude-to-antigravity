import pytest
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
import git

from claude_to_antigravity.input_handler import (
    is_git_url,
    check_git_installed,
    resolve_source,
    ResolvedSource
)
from claude_to_antigravity.cli import get_source_name

def test_is_git_url():
    assert is_git_url("https://github.com/user/repo") is True
    assert is_git_url("http://github.com/user/repo") is True
    assert is_git_url("git@github.com:user/repo.git") is True
    assert is_git_url("ssh://git@github.com/user/repo.git") is True
    assert is_git_url("/path/to/local/dir") is False
    assert is_git_url("./local/dir") is False

@patch("shutil.which")
def test_check_git_installed(mock_which):
    mock_which.return_value = "/usr/bin/git"
    # Should not raise exception
    check_git_installed()
    
    mock_which.return_value = None
    with pytest.raises(RuntimeError) as excinfo:
        check_git_installed()
    assert "Git binary not found" in str(excinfo.value)

def test_get_source_name():
    assert get_source_name("https://github.com/user/repo") == "repo"
    assert get_source_name("https://github.com/user/repo.git") == "repo"
    assert get_source_name("git@github.com:user/repo.git") == "repo"
    assert get_source_name("/path/to/local/my-folder/") == "my-folder"
    assert get_source_name("C:\\path\\to\\another-folder") == "another-folder"

def test_resolve_source_local_nonexistent():
    with pytest.raises(FileNotFoundError):
        with resolve_source("/nonexistent/path/to/some/dir"):
            pass

def test_resolve_source_local_file(tmp_path):
    temp_file = tmp_path / "test.txt"
    temp_file.write_text("hello")
    with pytest.raises(ValueError):
        with resolve_source(str(temp_file)):
            pass

def test_resolve_source_local_dir_no_git(tmp_path):
    with resolve_source(str(tmp_path)) as resolved:
        assert resolved.path.resolve() == tmp_path.resolve()
        assert resolved.is_remote is False
        assert resolved.is_git is False
        assert resolved.origin_url is None
        assert resolved.commit_hash is None

@patch("git.Repo")
def test_resolve_source_local_dir_with_git(mock_repo_cls, tmp_path):
    # Setup mock repo
    mock_repo = MagicMock()
    mock_repo.head.commit.hexsha = "abc123commit"
    mock_remote = MagicMock()
    mock_remote.url = "https://github.com/user/repo.git"
    mock_repo.remote.return_value = mock_remote
    mock_repo_cls.return_value = mock_repo
    
    with resolve_source(str(tmp_path)) as resolved:
        assert resolved.path.resolve() == tmp_path.resolve()
        assert resolved.is_remote is False
        assert resolved.is_git is True
        assert resolved.commit_hash == "abc123commit"
        assert resolved.origin_url == "https://github.com/user/repo.git"

@patch("shutil.which")
@patch("git.Repo.clone_from")
def test_resolve_source_remote_git(mock_clone, mock_which):
    mock_which.return_value = "/usr/bin/git"
    
    # Setup mock cloned repo
    mock_repo = MagicMock()
    mock_repo.head.commit.hexsha = "clonedcommit123"
    mock_clone.return_value = mock_repo
    
    git_url = "https://github.com/user/repo.git"
    with resolve_source(git_url) as resolved:
        assert resolved.is_remote is True
        assert resolved.is_git is True
        assert resolved.commit_hash == "clonedcommit123"
        assert resolved.origin_url == git_url
        assert resolved.path.exists()
        # Verify it created a temp directory
        assert "claude_to_antigravity_" in resolved.path.name
        temp_dir_path = resolved.path
        
    # Check that temp directory is cleaned up after context exit
    assert not temp_dir_path.exists()

@patch("shutil.which")
@patch("git.Repo.clone_from")
def test_resolve_source_remote_clone_failure(mock_clone, mock_which):
    mock_which.return_value = "/usr/bin/git"
    mock_clone.side_effect = git.exc.GitCommandError("clone", "failed status")
    
    with pytest.raises(RuntimeError) as excinfo:
        with resolve_source("https://github.com/user/repo.git"):
            pass
    assert "Failed to clone git repository" in str(excinfo.value)
