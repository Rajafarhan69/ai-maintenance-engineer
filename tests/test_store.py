"""The run-time store keeps values in files, and in a Postgres database when DATABASE_URL is set."""
import sys
import types

from src import store


def test_files_only(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "STATE_DIR", tmp_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert store.read("x", []) == []
    store.write("x", [{"id": "WO-1"}])
    assert store.read("x", []) == [{"id": "WO-1"}]
    assert (tmp_path / "x.json").exists()


class _FakeCursor:
    def __init__(self, db):
        self.db, self.description, self._rows = db, None, []

    def execute(self, sql, args=()):
        s = " ".join(sql.split())
        self.description, self._rows = None, []
        if s.startswith("SELECT value"):
            self.description = [("value",)]
            self._rows = [[self.db[args[0]]]] if args[0] in self.db else []
        elif s.startswith("SELECT 1"):
            self.description, self._rows = [("x",)], [[1]]
        elif s.startswith("INSERT"):
            self.db[args[0]] = args[1]

    def fetchall(self):
        return self._rows


class _FakeConn:
    autocommit = False

    def __init__(self, db):
        self.db = db

    def cursor(self):
        return _FakeCursor(self.db)


def test_database_survives_a_restart(tmp_path, monkeypatch):
    db: dict = {}
    fake = types.ModuleType("pg8000.dbapi")
    fake.connect = lambda **kw: _FakeConn(db)
    monkeypatch.setitem(sys.modules, "pg8000", types.ModuleType("pg8000"))
    monkeypatch.setitem(sys.modules, "pg8000.dbapi", fake)
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p%40ss@db.example.com:5432/app")
    monkeypatch.setattr(store, "STATE_DIR", tmp_path)
    monkeypatch.setattr(store, "_conn", None)
    monkeypatch.setattr(store, "_db_broken", False)
    assert store.using_database()
    store.write("work_orders", [{"id": "WO-7"}])
    (tmp_path / "work_orders.json").unlink()          # the app restarts: local files are gone
    assert store.read("work_orders", []) == [{"id": "WO-7"}]
