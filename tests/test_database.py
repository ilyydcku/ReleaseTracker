import sqlite3
import pytest
from app.database import Database
from app.repository import Repository

def test_persistence(tmp_path):
    path = tmp_path / "test.db"
    repo = Repository(Database(path))
    vid = repo.create_version("1.0", "", "2026-01-01", None)
    repo.create_bug(vid, "Ошибка", "Описание", "blocker", "open", "", "2026-01-01", None)
    again = Repository(Database(path))
    assert again.versions()[0]["name"] == "1.0"
    assert again.bugs()[0]["version_id"] == vid

def test_fk_and_unique(tmp_path):
    repo = Repository(Database(tmp_path / "test.db"))
    repo.create_version("1.0", "", "2026-01-01", None)
    with pytest.raises(sqlite3.IntegrityError):
        repo.create_version("1.0", "", "2026-01-01", None)
    with pytest.raises(sqlite3.IntegrityError):
        repo.create_bug(999, "Ошибка", "Описание", "major", "open", "", "2026-01-01", None)
    assert repo.bugs() == []

def test_invalid_closed_at(tmp_path):
    repo = Repository(Database(tmp_path / "test.db"))
    vid = repo.create_version("1.0", "", "2026-01-01", None)
    with pytest.raises(sqlite3.IntegrityError):
        repo.create_bug(vid, "Ошибка", "Описание", "major", "closed", "", "2026-01-01", None)
