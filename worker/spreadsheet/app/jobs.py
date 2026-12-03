"""The work of the three tasks, free of Celery: what each reads from S3, what it computes, what it stores."""

import hashlib
import json
import tempfile
from collections.abc import Callable
from pathlib import Path

from app.analysis.analyzer import analyze_file
from app.analysis.limits import Limits
from app.analysis.readers import UnreadableFile, UnsupportedFormat
from app.analysis.tables import table_key, write_tables
from app.chart.limits import ChartLimits
from app.chart.render import ChartError, check_spec, render_chart
from app.contracts import chart_key, profile_key
from app.query.engine import QueryError, TableSpec, listing, run_query
from app.query.limits import QueryLimits
from app.storage import Storage

Progress = Callable[[float, float | None, str], None]


class JobError(Exception):
    """The task cannot be done as asked: the message says what to change (it ends in the task's error)."""


def _no_progress(current: float, total: float | None = None, message: str = "") -> None:
    pass


def profile(
    storage: Storage,
    s3_key: str,
    limits: Limits | None = None,
    work_dir: Path | None = None,
    progress: Progress = _no_progress,
) -> dict:
    """Profiles a spreadsheet and writes its profile.json and one Parquet per sheet, next to it.

    The file goes from S3 to a temporary file, is analysed in one bounded-memory pass, then read again to write
    the typed Parquet copies that `query` and `chart` read. The profile.json goes last: a profile that exists
    always has its tables."""
    limits = limits or Limits()
    result_key = profile_key(s3_key)
    try:
        size = storage.size(s3_key)
    except Exception as error:
        raise JobError(f"{s3_key} n'est pas lisible sur S3 ({type(error).__name__}).") from error
    if size > limits.max_file_bytes:
        raise JobError(
            f"Le fichier fait {size // 2**20} Mo, au-delà de la limite de {limits.max_file_bytes // 2**20} Mo."
        )
    try:
        with tempfile.TemporaryDirectory(dir=work_dir) as tmp:
            # The extension stays: readers decide the format from it.
            local = Path(tmp) / f"source{Path(s3_key).suffix.lower()}"
            progress(1, 4, "Téléchargement")
            storage.download(s3_key, local)
            progress(2, 4, "Analyse")
            result = analyze_file(local, Path(s3_key).name, limits)
            progress(3, 4, "Copies Parquet")
            tables = Path(tmp) / "tables"
            tables.mkdir()
            for index, described in write_tables(local, Path(s3_key).name, result, tables, limits).items():
                result["sheets"][index]["table"] = described
                storage.upload_file(table_key(result_key, index), tables / f"{index}.parquet")
    except (UnsupportedFormat, UnreadableFile) as error:
        raise JobError(str(error)) from error
    result["source_key"] = s3_key
    storage.upload_json(result_key, json.dumps(result, ensure_ascii=False, allow_nan=False).encode())
    progress(4, 4, "Terminé")
    return summary(result_key, result)


def summary(result_key: str, result: dict) -> dict:
    """What `profile` returns: the sheets and their columns as SQL sees them (the rest is in the profile.json)."""
    sheets = []
    for sheet in result["sheets"]:
        table = sheet.get("table")
        columns = table["columns"] if table else []
        sheets.append(
            {
                "index": sheet["index"],
                "name": sheet["name"],
                "rows": sheet["rows"],
                "truncated": sheet["truncated"],
                "queryable": bool(table),
                "columns": columns,
            }
        )
    return {
        "s3_key": result_key,
        "file": result["file"],
        "truncated": any(sheet["truncated"] for sheet in result["sheets"]),
        "sheets": sheets,
        "warnings": list(result.get("warnings", [])),
    }


def load_tables(storage: Storage, profile_keys: list[str], work_dir: Path, limits: QueryLimits) -> list[TableSpec]:
    """Downloads the Parquet of every queryable sheet of the files, and names them for SQL (f1, f2...)."""
    if len(profile_keys) > limits.max_files:
        raise QueryError(f"Trop de fichiers dans la requête ({len(profile_keys)}) : {limits.max_files} au maximum.")
    specs: list[TableSpec] = []
    total = 0
    for number, key in enumerate(profile_keys, start=1):
        try:
            analysis = storage.read_json(key)
        except Exception as error:  # a miss or a bad JSON: nothing can be queried from it
            raise QueryError(f"{key} n'est pas lisible ({type(error).__name__}) : lancer d'abord `profile`.") from error
        name = analysis.get("file", {}).get("name", key)
        queryable = [sheet for sheet in analysis.get("sheets", []) if sheet.get("table")]
        if not queryable:
            raise QueryError(f"Le fichier {name} n'a pas de table interrogeable (fichier vide).")
        for sheet in queryable:
            parquet = table_key(key, sheet["index"])
            total += storage.size(parquet)
            if total > limits.max_table_bytes:
                raise QueryError(
                    f"Fichiers trop volumineux pour une seule requête (plus de {limits.max_table_bytes // 2**20} Mo "
                    "de données) : interrogez moins de fichiers."
                )
            local = work_dir / f"f{number}_{sheet['index']}.parquet"
            storage.download(parquet, local)
            specs.append(
                TableSpec(
                    ref=f"f{number}",
                    sheet=sheet["name"] or f"sheet_{sheet['index']}",
                    path=local,
                    columns=sheet["table"]["columns"],
                )
            )
    return specs


def _failure(error: Exception, tables: list[TableSpec]) -> JobError:
    message = str(error)
    if tables:
        lines = [
            f"  {t['table']} ({', '.join(c['name'] + ' ' + c['type'] for c in t['columns'])})" for t in listing(tables)
        ]
        message += "\nTables disponibles :\n" + "\n".join(lines)
    return JobError(message)


def query(
    storage: Storage,
    profile_keys: list[str],
    sql: str,
    max_rows: int | None = None,
    limits: QueryLimits | None = None,
    work_dir: Path | None = None,
) -> dict:
    """Runs one SELECT over the Parquet of the files, sandboxed (see app.query.engine), with a bounded result.
    A query that cannot run (syntax, unknown table, too heavy...) fails with a message that says what can be
    queried."""
    limits = limits or QueryLimits()
    if max_rows:
        limits = QueryLimits(**{**limits.__dict__, "max_rows": max_rows})
    tables: list[TableSpec] = []
    try:
        with tempfile.TemporaryDirectory(dir=work_dir, prefix="query_") as tmp:
            sandbox = Path(tmp)
            tables = load_tables(storage, profile_keys, sandbox, limits)
            result = run_query(sql, tables, sandbox, limits)
    except QueryError as error:
        raise _failure(error, tables) from error
    return {**result, "tables": listing(tables)}


def chart(
    storage: Storage,
    profile_keys: list[str],
    sql: str,
    spec: dict,
    s3_key: str | None = None,
    max_points: int | None = None,
    limits: ChartLimits | None = None,
    query_limits: QueryLimits | None = None,
    work_dir: Path | None = None,
) -> dict:
    """Runs the query and draws its result as a PNG, stored at `s3_key` (by default in a `charts` folder next
    to the files). A chart that cannot be drawn as asked fails with a message that says what to change."""
    limits = limits or ChartLimits()
    if max_points:
        limits = ChartLimits(**{**limits.__dict__, "max_points": max_points})
    base = query_limits or QueryLimits()
    # The bounds of any query (time, memory, files), with room for the points of the chart.
    query_limits = QueryLimits(
        max_rows=limits.max_points,
        max_result_chars=50_000_000,
        timeout_seconds=base.timeout_seconds,
        memory_limit=base.memory_limit,
        threads=base.threads,
        max_table_bytes=base.max_table_bytes,
        max_files=base.max_files,
    )
    tables: list[TableSpec] = []
    columns: list[dict] = []
    try:
        check_spec(spec)
        with tempfile.TemporaryDirectory(dir=work_dir, prefix="chart_") as tmp:
            sandbox = Path(tmp)
            tables = load_tables(storage, profile_keys, sandbox, query_limits)
            result = run_query(sql, tables, sandbox, query_limits)
        columns = result["columns"]
        png, width, height = render_chart(spec, columns, result["rows"], result["truncated"], limits)
    except ChartError as error:
        message = (
            f"{error}\nColonnes du résultat : {json.dumps(columns, ensure_ascii=False)}" if columns else str(error)
        )
        raise JobError(message) from error
    except QueryError as error:
        raise _failure(error, tables) from error
    if not s3_key:
        digest = hashlib.sha256(json.dumps([profile_keys, sql, spec], sort_keys=True).encode()).hexdigest()[:16]
        s3_key = chart_key(profile_keys[0], digest)
    storage.upload_bytes(s3_key, png, "image/png")
    return {"s3_key": s3_key, "width": width, "height": height, "truncated": result["truncated"]}
