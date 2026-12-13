"""Unit tests: schemas, models and config in isolation (no HTTP, no real DB)."""
import pytest
from pydantic import ValidationError

from app import config
from app.models import Item, Locker, utc_now
from app.schemas import ItemCreate, LockerCreate


# ---------- schema validation ----------
def test_locker_schema_accepts_minimal_payload():
    locker = LockerCreate(locker_number="A-1", location="North Hall")
    assert locker.student_name is None


@pytest.mark.parametrize("field", ["locker_number", "location"])
def test_locker_schema_rejects_empty_required_strings(field):
    data = {"locker_number": "A-1", "location": "North Hall", field: ""}
    with pytest.raises(ValidationError):
        LockerCreate(**data)


def test_locker_schema_rejects_too_long_locker_number():
    with pytest.raises(ValidationError):
        LockerCreate(locker_number="x" * 51, location="North Hall")


def test_item_schema_rejects_non_positive_locker_id():
    with pytest.raises(ValidationError):
        ItemCreate(name="Notebook", locker_id=0)


def test_item_schema_allows_unassigned_item():
    item = ItemCreate(name="Notebook")
    assert item.locker_id is None and item.description is None


# ---------- models ----------
def test_utc_now_is_timezone_aware():
    assert utc_now().tzinfo is not None


def test_locker_and_item_relationship_in_memory():
    locker = Locker(locker_number="A-1", location="North Hall")
    item = Item(name="Notebook", locker=locker)
    assert item in locker.items


# ---------- config ----------
def test_database_url_defaults_to_local_sqlite(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert config.get_database_url() == config.DEFAULT_DATABASE_URL


def test_database_url_comes_from_environment(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:////data/lockers.db")
    assert config.get_database_url() == "sqlite:////data/lockers.db"


def test_blank_database_url_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "   ")
    assert config.get_database_url() == config.DEFAULT_DATABASE_URL


def test_app_version_defaults_to_dev_and_reads_env(monkeypatch):
    monkeypatch.delenv("APP_VERSION", raising=False)
    assert config.get_app_version() == "dev"
    monkeypatch.setenv("APP_VERSION", "abc123")
    assert config.get_app_version() == "abc123"
