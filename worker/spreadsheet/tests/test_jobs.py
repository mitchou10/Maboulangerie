import json

import jsonschema
import pytest

from app import contracts, jobs

CSV = (
    b"region,product,amount,day\n"
    b"North,Bread,120.5,2026-01-01\n"
    b"North,Cake,80,2026-01-02\n"
    b"South,Bread,200,2026-01-03\n"
    b"South,Cake,50.25,2026-01-04\n"
)


@pytest.fixture
def profiled(s3):
    s3.put("data/sales.csv", CSV)
    return jobs.profile(s3, "data/sales.csv")


def test_profile_writes_the_profile_and_the_parquet_next_to_the_file(s3, profiled) -> None:
    jsonschema.validate(profiled, contracts.PROFILE_OUTPUT_SCHEMA)
    assert json.loads(json.dumps(profiled)) == profiled
    assert profiled["s3_key"] == "data/tables/sales.csv/profile.json"
    assert "data/tables/sales.csv/0.parquet" in s3.objects
    (sheet,) = profiled["sheets"]
    assert sheet["rows"] == 4 and sheet["queryable"] is True
    assert [c["name"] for c in sheet["columns"]] == ["region", "product", "amount", "day"]
    assert {c["name"]: c["sql_type"] for c in sheet["columns"]}["amount"] == "DOUBLE"
    # The profile.json says where it comes from.
    assert json.loads(s3.objects[profiled["s3_key"]])["source_key"] == "data/sales.csv"


def test_profile_reports_its_progress(s3) -> None:
    s3.put("a.csv", CSV)
    steps = []
    jobs.profile(s3, "a.csv", progress=lambda current, total=None, message="": steps.append(current))
    assert steps == [1, 2, 3, 4]


def test_profile_refuses_what_is_not_a_spreadsheet_and_stores_nothing(s3) -> None:
    s3.put("notes.pdf", b"%PDF-1.7")
    with pytest.raises(jobs.JobError):
        jobs.profile(s3, "notes.pdf")
    assert set(s3.objects) == {"notes.pdf"}


def test_profile_of_a_missing_file_fails_with_its_key(s3) -> None:
    with pytest.raises(jobs.JobError, match="nope.csv"):
        jobs.profile(s3, "nope.csv")


def test_query_answers_and_lists_the_tables(s3, profiled) -> None:
    result = jobs.query(
        s3,
        [profiled["s3_key"]],
        'SELECT region, SUM(amount) AS total FROM f1."sales" GROUP BY region ORDER BY region',
    )
    jsonschema.validate(result, contracts.QUERY_OUTPUT_SCHEMA)
    assert result["rows"] == [["North", 200.5], ["South", 250.25]]
    assert [c["name"] for c in result["columns"]] == ["region", "total"]
    assert result["truncated"] is False
    assert result["tables"][0]["table"] == '"f1"."sales"'


def test_query_is_bounded_by_max_rows(s3, profiled) -> None:
    result = jobs.query(s3, [profiled["s3_key"]], 'SELECT * FROM f1."sales"', max_rows=2)
    assert len(result["rows"]) == 2 and result["truncated"] is True


@pytest.mark.parametrize(
    "sql",
    ['DROP TABLE f1."sales"', "SELECT 1; SELECT 2", "COPY (SELECT 1) TO '/tmp/x.csv'", "PRAGMA version"],
)
def test_query_only_runs_one_select(s3, profiled, sql) -> None:
    with pytest.raises(jobs.JobError):
        jobs.query(s3, [profiled["s3_key"]], sql)


def test_query_cannot_read_files_outside_the_tables(s3, profiled) -> None:
    with pytest.raises(jobs.JobError):
        jobs.query(s3, [profiled["s3_key"]], "SELECT * FROM read_csv('/etc/passwd')")


def test_a_failed_query_says_what_can_be_queried(s3, profiled) -> None:
    with pytest.raises(jobs.JobError) as error:
        jobs.query(s3, [profiled["s3_key"]], 'SELECT nope FROM f1."sales"')
    assert '"f1"."sales"' in str(error.value) and "amount" in str(error.value)


def test_query_of_a_file_that_was_not_profiled_says_so(s3) -> None:
    with pytest.raises(jobs.JobError, match="profile"):
        jobs.query(s3, ["data/tables/x.csv/profile.json"], "SELECT 1")


def test_query_joins_several_files(s3, profiled) -> None:
    s3.put("data/prices.csv", b"product,price\nBread,2\nCake,5\n")
    other = jobs.profile(s3, "data/prices.csv")
    result = jobs.query(
        s3,
        [profiled["s3_key"], other["s3_key"]],
        'SELECT s.product, SUM(s.amount * p.price) AS value FROM f1."sales" s '
        'JOIN f2."prices" p ON p.product = s.product GROUP BY s.product ORDER BY s.product',
    )
    assert result["rows"] == [["Bread", 641.0], ["Cake", 651.25]]


SPEC = {"type": "bar", "x": "region", "y": ["total"], "title": "Sales by region"}
SALES = 'SELECT region, SUM(amount) AS total FROM f1."sales" GROUP BY region'


def test_chart_stores_a_png_in_a_charts_folder_next_to_the_files(s3, profiled) -> None:
    result = jobs.chart(s3, [profiled["s3_key"]], SALES, SPEC)
    jsonschema.validate(result, contracts.CHART_OUTPUT_SCHEMA)
    assert result["s3_key"].startswith("data/charts/") and result["s3_key"].endswith(".png")
    assert s3.objects[result["s3_key"]].startswith(b"\x89PNG")
    assert (result["width"], result["height"]) == (900, 540)
    # The same question gives the same key.
    assert jobs.chart(s3, [profiled["s3_key"]], SALES, SPEC)["s3_key"] == result["s3_key"]


def test_chart_goes_where_it_is_told(s3, profiled) -> None:
    result = jobs.chart(s3, [profiled["s3_key"]], SALES, SPEC, s3_key="reports/sales.png")
    assert result["s3_key"] == "reports/sales.png" and "reports/sales.png" in s3.objects


@pytest.mark.parametrize("kind", ["bar", "barh", "line", "area", "scatter"])
def test_each_kind_of_chart_draws(s3, profiled, kind) -> None:
    sql = 'SELECT amount AS x, amount * 2 AS y FROM f1."sales"'
    spec = {"type": kind, "x": "x", "y": ["y"], "title": kind}
    assert jobs.chart(s3, [profiled["s3_key"]], sql, spec)["width"] == 900


def test_pie_and_histogram_draw(s3, profiled) -> None:
    assert jobs.chart(s3, [profiled["s3_key"]], SALES, {**SPEC, "type": "pie"})["height"] == 540
    sql = 'SELECT amount FROM f1."sales"'
    spec = {"type": "histogram", "x": "amount", "title": "Amounts"}
    assert jobs.chart(s3, [profiled["s3_key"]], sql, spec)["height"] == 540


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ({"type": "bar", "x": "region", "y": [], "title": "t"}, "y"),
        ({"type": "histogram", "x": "total", "y": ["total"], "title": "t"}, "histogramme"),
        ({"type": "pie", "x": "region", "y": ["total", "total"], "title": "t"}, "camembert"),
        ({"type": "bar", "x": "nope", "y": ["total"], "title": "t"}, "nope"),
    ],
)
def test_a_chart_that_cannot_be_drawn_says_why(s3, profiled, spec, message) -> None:
    with pytest.raises(jobs.JobError, match=message):
        jobs.chart(s3, [profiled["s3_key"]], SALES, spec)


def test_a_failed_chart_gives_the_columns_of_the_result(s3, profiled) -> None:
    spec = {"type": "bar", "x": "region", "y": ["nope"], "title": "t"}
    with pytest.raises(jobs.JobError, match="total"):
        jobs.chart(s3, [profiled["s3_key"]], SALES, spec)
    assert not any(key.startswith("data/charts/") for key in s3.objects)


@pytest.mark.parametrize(
    ("schema", "value", "valid"),
    [
        (contracts.PROFILE_INPUT_SCHEMA, {"s3_key": "a.csv"}, True),
        (contracts.PROFILE_INPUT_SCHEMA, {"s3_key": ""}, False),
        (contracts.QUERY_INPUT_SCHEMA, {"tables": [{"s3_key": "p"}], "sql": "SELECT 1"}, True),
        (contracts.QUERY_INPUT_SCHEMA, {"tables": [], "sql": "SELECT 1"}, False),
        (contracts.QUERY_INPUT_SCHEMA, {"tables": [{"s3_key": "p"}], "sql": ""}, False),
        (contracts.QUERY_PARAMS_SCHEMA, {"max_rows": 5001}, False),
        (contracts.CHART_INPUT_SCHEMA, {"tables": [{"s3_key": "p"}], "sql": "s", "spec": SPEC}, True),
        (
            contracts.CHART_INPUT_SCHEMA,
            {"tables": [{"s3_key": "p"}], "sql": "s", "spec": {**SPEC, "type": "radar"}},
            False,
        ),
        (contracts.CHART_INPUT_SCHEMA, {"tables": [{"s3_key": "p"}], "sql": "s", "spec": {**SPEC, "extra": 1}}, False),
        (contracts.CHART_PARAMS_SCHEMA, {"max_points": 0}, False),
    ],
)
def test_the_declared_schemas(schema, value, valid) -> None:
    assert jsonschema.Draft202012Validator(schema).is_valid(value) is valid
