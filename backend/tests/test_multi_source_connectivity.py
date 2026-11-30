from pathlib import Path

import pytest

from app.models.entities import MigrationProject, MigrationSource
from app.services.engine import add_source
from app.services.rules import map_sqlserver_type
from app.services.source_adapters import (
    DEFAULT_PORTS,
    MySQLAdapter,
    OracleAdapter,
    PostgreSQLAdapter,
    SQLServerAdapter,
    SnowflakeAdapter,
    adapter_for_source,
    decrypt_password,
    normalize_engine,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("mssql", "SQLSERVER"),
        ("postgres", "POSTGRESQL"),
        ("mariadb", "MYSQL"),
        ("oracle", "ORACLE"),
        ("sf", "SNOWFLAKE"),
        ("snowflake_cloud", "SNOWFLAKE"),
    ],
)
def test_engine_aliases_are_normalized(value, expected):
    assert normalize_engine(value) == expected


def test_source_profiles_preserve_engine_specific_configuration(db):
    db.add(MigrationProject(id="PRJ", name="multi-source"))
    db.commit()
    source = add_source(
        db, "PRJ", "warehouse", "db.example", "analytics",
        engine="POSTGRESQL", schema_name="reporting", username="reader",
        password="not-plain-text", options={"ssl_mode": "require"},
    )
    assert source.port == DEFAULT_PORTS["POSTGRESQL"]
    assert source.credential_ciphertext != "not-plain-text"
    assert decrypt_password(source.credential_ciphertext) == "not-plain-text"
    assert isinstance(adapter_for_source(source), PostgreSQLAdapter)


@pytest.mark.parametrize(
    ("engine", "adapter"),
    [("SQLSERVER", SQLServerAdapter), ("POSTGRESQL", PostgreSQLAdapter),
     ("MYSQL", MySQLAdapter), ("ORACLE", OracleAdapter), ("SNOWFLAKE", SnowflakeAdapter)],
)
def test_abstract_factory_selects_adapter(engine, adapter):
    source = MigrationSource(id="SRC", project_id="PRJ", profile_name="x", server_name="host",
                             database_name="db", engine=engine, options_json="{}")
    assert isinstance(adapter_for_source(source), adapter)


@pytest.mark.parametrize(
    ("source_type", "target_type"),
    [("integer", "INT"), ("boolean", "BOOLEAN"), ("bytea", "BINARY"),
     ("varchar2", "STRING"), ("number(19,0)", "DECIMAL(19,0)"), ("longblob", "BINARY"),
     ("variant", "STRING"), ("timestamp_ntz", "TIMESTAMP"), ("timestamp_ltz", "TIMESTAMP"),
     ("float8", "DOUBLE"), ("array", "STRING")],
)
def test_cross_database_types_map_to_canonical_delta_types(source_type, target_type):
    assert map_sqlserver_type(source_type) == target_type


def test_snowflake_source_profile_and_adapter_discovery(client, auth_headers, monkeypatch):
    import sys
    from types import SimpleNamespace

    pid = client.post("/api/projects", headers=auth_headers, json={"name": "Snowflake Cloud"}).json()["id"]
    created = client.post(
        f"/api/projects/{pid}/sources",
        headers=auth_headers,
        json={
            "profile_name": "SnowflakeProd",
            "server_name": "xy12345.us-east-1.snowflakecomputing.com",
            "database_name": "ANALYTICS_DB",
            "engine": "SNOWFLAKE",
            "schema_name": "PUBLIC",
            "username": "sf_reader",
            "password": "sf-secret-password",
            "warehouse": "COMPUTE_WH",
            "role": "SYSADMIN",
        },
    )
    assert created.status_code == 200
    assert created.json()["engine"] == "SNOWFLAKE"

    src = MigrationSource(
        id="SRC_SF",
        project_id=pid,
        profile_name="SnowflakeProd",
        server_name="xy12345.us-east-1.snowflakecomputing.com",
        database_name="ANALYTICS_DB",
        engine="SNOWFLAKE",
        port=443,
        schema_name="PUBLIC",
        username="sf_reader",
        options_json='{"warehouse": "COMPUTE_WH", "role": "SYSADMIN"}',
    )
    adapter = adapter_for_source(src)
    assert isinstance(adapter, SnowflakeAdapter)
    assert adapter._account_identifier() == "xy12345.us-east-1"

    class FakeCursor:
        def __init__(self):
            self.last_sql = ""
            self.description = []

        def execute(self, sql, params=None):
            self.last_sql = sql
            if "INFORMATION_SCHEMA.TABLES" in sql:
                self.description = [("schema_name",), ("object_name",), ("object_type",)]
            elif "INFORMATION_SCHEMA.COLUMNS" in sql:
                self.description = [
                    ("schema_name",), ("object_name",), ("column_name",), ("ordinal",),
                    ("data_type",), ("max_length",), ("precision",), ("scale",),
                    ("is_nullable",), ("column_default",), ("is_identity",),
                ]
            elif "SHOW PRIMARY KEYS" in sql:
                self.description = [("schema_name",), ("table_name",), ("column_name",), ("key_sequence",), ("constraint_name",)]

        def fetchone(self):
            return ("ANALYTICS_DB", "SF_READER", "8.12.0", "COMPUTE_WH", "SYSADMIN")

        def fetchall(self):
            if "INFORMATION_SCHEMA.TABLES" in self.last_sql:
                return [("PUBLIC", "ORDERS", "BASE TABLE" if False else "TABLE")]
            if "INFORMATION_SCHEMA.COLUMNS" in self.last_sql:
                return [
                    ("PUBLIC", "ORDERS", "ORDER_ID", 1, "NUMBER", None, 38, 0, "NO", None, "YES"),
                    ("PUBLIC", "ORDERS", "CREATED_AT", 2, "TIMESTAMP_NTZ", None, None, None, "YES", None, "NO"),
                    ("PUBLIC", "ORDERS", "PAYLOAD", 3, "VARIANT", None, None, None, "YES", None, "NO"),
                ]
            if "SHOW PRIMARY KEYS" in self.last_sql:
                return [("PUBLIC", "ORDERS", "ORDER_ID", 1, "PK_ORDERS")]
            return []

        def close(self):
            pass

    class FakeConn:
        def cursor(self):
            return FakeCursor()

        def close(self):
            pass

    connect_calls = []

    def fake_connect(**kwargs):
        connect_calls.append(kwargs)
        return FakeConn()

    monkeypatch.setitem(sys.modules, "snowflake", SimpleNamespace(connector=SimpleNamespace(connect=fake_connect)))
    monkeypatch.setitem(sys.modules, "snowflake.connector", SimpleNamespace(connect=fake_connect))

    test_res = adapter.test_connection()
    assert test_res["ok"] is True
    assert test_res["engine"] == "SNOWFLAKE"
    assert test_res["warehouse"] == "COMPUTE_WH"
    assert connect_calls[0]["account"] == "xy12345.us-east-1"

    snap = adapter.discover_catalog()
    assert snap["database"] == "ANALYTICS_DB"
    assert len(snap["objects"]) == 1
    obj = snap["objects"][0]
    assert obj["name"] == "ORDERS"
    assert obj["columns"][0]["identity"] is True
    assert obj["columns"][1]["type"] == "datetime"
    assert obj["constraints"][0]["columns"] == ["ORDER_ID"]


def test_stage_one_ui_exposes_all_engines_and_dynamic_fields():
    app = (Path(__file__).parents[2] / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    for engine in ("SQLSERVER", "POSTGRESQL", "MYSQL", "ORACLE", "SNOWFLAKE"):
        assert engine in app
    for field in ("ssl_mode", "charset", "service_name", "schema_name", "warehouse"):
        assert field in app
