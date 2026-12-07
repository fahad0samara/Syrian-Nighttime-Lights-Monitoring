import ast
import hashlib
import sqlite3
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_all_direct_boundary_geopackage_connections_are_read_only():
    connections = []
    for script in sorted((ROOT / "scripts").glob("*.py")):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(script.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not (
                isinstance(func, ast.Attribute)
                and func.attr == "connect"
                and isinstance(func.value, ast.Name)
                and func.value.id == "sqlite3"
                and node.args
                and "ADM_GPKG" in ast.unparse(node.args[0])
            ):
                continue
            call = ast.unparse(node)
            connections.append((script.name, node.lineno, call))
            assert "mode=ro" in call, (script.name, node.lineno, call)
            assert any(
                keyword.arg == "uri"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value is True
                for keyword in node.keywords
            ), (script.name, node.lineno, call)

    assert len(connections) == 64


def test_audit_and_reconciliation_geopackages_are_opened_read_only():
    targets = (
        ("audit_2024_12_4dc1.py", "gpkg_path"),
        ("audit_2025_01_4df1.py", "gpkg_path"),
        ("audit_2025_02_4di1.py", "gpkg_path"),
        ("audit_2025_03_4dl1.py", "gpkg_path"),
        ("audit_2025_04_4do1.py", "gpkg_spatial"),
        ("audit_2025_04_4do3.py", "B"),
        ("audit_2025_04_4do4.py", "B"),
        ("reconcile_phase_4dr_1_2.py", "BND"),
    )
    for filename, variable in targets:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(
                (ROOT / "scripts" / filename).read_text(encoding="utf-8-sig")
            )
        calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "connect"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "sqlite3"
            and node.args
            and variable in ast.unparse(node.args[0])
        ]
        assert len(calls) == 1, filename
        call = calls[0]
        assert "mode=ro" in ast.unparse(call), filename
        assert any(
            keyword.arg == "uri"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value is True
            for keyword in call.keywords
        ), filename


def test_every_sqlite_connection_in_scripts_uses_read_only_uri_mode():
    connection_count = 0
    for script in sorted((ROOT / "scripts").glob("*.py")):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(script.read_text(encoding="utf-8-sig"))
        assignments = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        assignments.setdefault(target.id, []).append(
                            ast.unparse(node.value)
                        )
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                if node.value is not None:
                    assignments.setdefault(node.target.id, []).append(
                        ast.unparse(node.value)
                    )

        for node in ast.walk(tree):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "connect"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "sqlite3"
            ):
                continue
            connection_count += 1
            call_source = ast.unparse(node)
            argument_names = (
                {
                    child.id
                    for child in ast.walk(node.args[0])
                    if isinstance(child, ast.Name)
                }
                if node.args
                else set()
            )
            resolved_source = (
                call_source
                + " "
                + " ".join(
                    value
                    for name in argument_names
                    for value in assignments.get(name, [])
                )
            )
            assert "mode=ro" in resolved_source, (
                script.name,
                node.lineno,
                call_source,
            )
            assert any(
                keyword.arg == "uri"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value is True
                for keyword in node.keywords
            ), (script.name, node.lineno, call_source)

    assert connection_count == 76


def test_read_only_sqlite_uri_rejects_mutation_and_preserves_database(tmp_path):
    database = tmp_path / "boundary database.gpkg"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE boundary_check (id INTEGER PRIMARY KEY)")
        connection.execute("INSERT INTO boundary_check (id) VALUES (1)")

    before = hashlib.sha256(database.read_bytes()).hexdigest()
    uri = f"file:{database.as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    try:
        assert (
            connection.execute("SELECT COUNT(*) FROM boundary_check").fetchone()[0] == 1
        )
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("INSERT INTO boundary_check (id) VALUES (2)")
    finally:
        connection.close()

    after = hashlib.sha256(database.read_bytes()).hexdigest()
    assert after == before
