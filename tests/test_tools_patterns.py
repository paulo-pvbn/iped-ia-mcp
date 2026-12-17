import asyncio
import csv

import pytest

from iped_mcp.tools import context as ctx
from iped_mcp.tools import patterns
from iped_mcp.webapi import Registry, WebApi
from tests.fake_iped import FakeIped


def run(coro):
    return asyncio.run(coro)


CONFIG = """# configuração de exemplo
formatRegexMatches = true

BR_CPF, false = \\d{3}\\.\\d{3}\\.\\d{3}-\\d{2}
  # TIPO_COMENTADO = x
MEU_TIPO = abc=def
EMAIL, true, 3 = [a-z]+@[a-z.]+
linha solta sem igual
"""


def make_case(case_dir) -> FakeIped:
    f = FakeIped()
    f.add("A", 1, name="a.txt", path="/A/a.txt", Regex__BR_CPF=["111.111.111-11", "222.222.222-22", "111.111.111-11"])
    f.add("A", 2, name="b.txt", path="/A/b.txt", Regex__BR_CPF=["111.111.111-11"], Regex__EMAIL=["x@y.com"])
    f.add("A", 3, name="c.txt", Regex__BR_CPF=["333.333.333-33"], Regex__MEU_TIPO=["abc"])
    f.add("A", 4, name="d.txt")
    f.paths["A"] = str(case_dir)
    return f


@pytest.fixture
def case_dir(tmp_path):
    conf = tmp_path / "caso" / "iped" / "conf"
    conf.mkdir(parents=True)
    (conf / "RegexConfig.txt").write_text(CONFIG, encoding="utf-8")
    return tmp_path / "caso"


@pytest.fixture
def fake(tmp_path, case_dir, monkeypatch):
    monkeypatch.setenv("IPED_MCP_EXPORT_DIR", str(tmp_path / "export"))
    f = make_case(case_dir)
    ctx.use_registry(Registry({"e": WebApi("http://x", transport=f.transport(), backoff=0)}))
    yield f
    ctx.use_registry(None)


# ------------------------------------------------------------------------------------------- type_name
def test_type_name():
    assert patterns.type_name("BR_CPF") == "BR_CPF"
    assert patterns.type_name("Regex:BR_CPF") == "BR_CPF"
    assert patterns.type_name(" regex:EMAIL ") == "EMAIL"
    assert patterns.type_name("CPF") == "CPF"


# ----------------------------------------------------------------------------------- types_from_config
def test_types_from_config(case_dir):
    assert patterns.types_from_config(str(case_dir)) == ["BR_CPF", "MEU_TIPO", "EMAIL"]


def test_types_from_config_alternate_folder(tmp_path):
    (tmp_path / "conf").mkdir()
    (tmp_path / "conf" / "RegexConfig.txt").write_text("X_Y = 1\n", encoding="utf-8")
    assert patterns.types_from_config(str(tmp_path)) == ["X_Y"]


def test_types_from_config_missing(tmp_path):
    assert patterns.types_from_config(None) == []
    assert patterns.types_from_config("") == []
    assert patterns.types_from_config(str(tmp_path / "nao_existe")) == []


# ----------------------------------------------------------------------------------------- regex_types
def test_regex_types_counts_and_order(fake):
    out = run(patterns.regex_types("A"))
    assert out["types"] == [
        {"attribute": "Regex:BR_CPF", "items": 3},
        {"attribute": "Regex:MEU_TIPO", "items": 1},
        {"attribute": "Regex:EMAIL", "items": 1},
    ]
    assert out["from_case_config"] is True
    # tipos da config + padrões, sem repetir
    assert out["checked"] == len(set(patterns.DEFAULT_TYPES) | {"MEU_TIPO"})
    assert "failed" not in out


def test_regex_types_without_config_uses_defaults(fake, tmp_path):
    fake.paths["A"] = str(tmp_path / "sem_config")
    out = run(patterns.regex_types("A"))
    assert out["from_case_config"] is False
    assert [t["attribute"] for t in out["types"]] == ["Regex:BR_CPF", "Regex:EMAIL"]
    assert out["checked"] == len(patterns.DEFAULT_TYPES)


def test_regex_types_reports_failed_types(fake):
    fake.reject.add("Regex\\:EMAIL:*")
    out = run(patterns.regex_types("A"))
    assert out["failed"] == ["EMAIL"]
    assert "Regex:EMAIL" not in [t["attribute"] for t in out["types"]]


# ---------------------------------------------------------------------------------------- regex_values
def test_regex_values_top_and_distinct(fake):
    out = run(patterns.regex_values("A", "Regex:BR_CPF", top=2))
    assert out["attribute"] == "Regex:BR_CPF"
    assert out["items"] == 3 and out["distinct_values"] == 3
    # valor repetido no mesmo item conta uma vez
    assert out["top"] == [{"value": "111.111.111-11", "items": 2}, {"value": "222.222.222-22", "items": 1}]
    assert "partial" not in out and "csv" not in out


def test_regex_values_csv(fake, tmp_path):
    out = run(patterns.regex_values("A", "BR_CPF", csv_export=True))
    path = out["csv"]
    assert path.startswith(str((tmp_path / "export").resolve()))
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh, delimiter=";"))
    assert rows[0] == ["valor", "itens", "doc_ids"]
    assert rows[1] == ["111.111.111-11", "2", "1 2"]
    assert sorted(r[0] for r in rows[1:]) == ["111.111.111-11", "222.222.222-22", "333.333.333-33"]


def test_regex_values_partial(fake, monkeypatch):
    monkeypatch.setenv("IPED_MCP_REGEX_MAX_ITEMS", "2")
    out = run(patterns.regex_values("A", "BR_CPF"))
    assert out["items"] == 3  # total de itens com o campo
    assert out["distinct_values"] == 2  # só os 2 primeiros itens foram lidos
    assert "2" in out["partial"]


def test_regex_values_unknown_type(fake):
    out = run(patterns.regex_values("A", "NADA"))
    assert out["items"] == 0 and out["distinct_values"] == 0 and out["top"] == []


# ----------------------------------------------------------------------------------------- regex_items
def test_regex_items(fake):
    out = run(patterns.regex_items("A", "Regex:BR_CPF", "111.111.111-11", limit=1))
    assert out["attribute"] == "Regex:BR_CPF" and out["value"] == "111.111.111-11"
    assert out["total"] == 2 and out["truncated"] is True
    assert out["items"] == [{"doc_id": 1, "name": "a.txt", "path": "/A/a.txt"}]


def test_regex_items_no_hits(fake):
    out = run(patterns.regex_items("A", "BR_CPF", "999"))
    assert out["total"] == 0 and out["items"] == [] and out["truncated"] is False
