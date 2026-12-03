"""The contracts of the tasks (JSON Schema), declared to the backend and checked by it and by the SDK."""

import posixpath

from app.chart.limits import ChartLimits
from app.query.limits import QueryLimits

# A profile.json written by `profile`: the handle to give to `query` and `chart` to read a file.
_PROFILE_KEY = {
    "type": "string",
    "minLength": 1,
    "description": "S3 key of the profile.json of a file, as returned by the `profile` task.",
}

_TABLES = {
    "type": "array",
    "minItems": 1,
    "maxItems": QueryLimits().max_files,
    "description": "The files that can be queried, named f1, f2... in this order: one schema per file, one "
    'table per sheet, e.g. SELECT * FROM f1."Ventes" v JOIN f2."Clients" c ON c.id = v.client_id.',
    "items": {
        "type": "object",
        "properties": {"s3_key": _PROFILE_KEY},
        "required": ["s3_key"],
        "additionalProperties": False,
    },
}

_SQL = {
    "type": "string",
    "minLength": 1,
    "maxLength": 20_000,
    "description": "One SELECT statement (WITH allowed). Nothing else runs.",
}

PROFILE_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {
            "type": "string",
            "minLength": 1,
            "description": "S3 key of a csv, xlsx, xls or ods file.",
        }
    },
    "required": ["s3_key"],
    "additionalProperties": False,
}

_COLUMN = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "sql_type": {"type": "string"}},
    "required": ["name", "sql_type"],
}

PROFILE_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string", "description": "The profile.json, next to the Parquet of each sheet."},
        "file": {"type": "object"},
        "truncated": {"type": "boolean"},
        "sheets": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "name": {"type": "string"},
                    "rows": {"type": "integer"},
                    "truncated": {"type": "boolean"},
                    "queryable": {"type": "boolean"},
                    "columns": {"type": "array", "items": _COLUMN},
                },
                "required": ["index", "name", "rows", "truncated", "queryable", "columns"],
            },
        },
        "warnings": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["s3_key", "file", "truncated", "sheets", "warnings"],
}

QUERY_INPUT_SCHEMA = {
    "type": "object",
    "properties": {"tables": _TABLES, "sql": _SQL},
    "required": ["tables", "sql"],
    "additionalProperties": False,
}

QUERY_PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "max_rows": {
            "type": "integer",
            "minimum": 1,
            "maximum": 5000,
            "default": QueryLimits().max_rows,
            "description": "Rows given back (the query itself may read millions).",
        }
    },
    "additionalProperties": False,
}

_TABLE_LISTING = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"table": {"type": "string"}, "columns": {"type": "array"}},
        "required": ["table", "columns"],
    },
}

QUERY_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "columns": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "type": {"type": "string"}},
                "required": ["name", "type"],
            },
        },
        "rows": {"type": "array", "items": {"type": "array"}},
        "truncated": {"type": "boolean"},
        "tables": _TABLE_LISTING,
    },
    "required": ["columns", "rows", "truncated", "tables"],
}

_NAME = {"type": "string", "minLength": 1, "maxLength": 200}

CHART_SPEC_SCHEMA = {
    "type": "object",
    "description": "What to draw from the result of the query: a description, never code.",
    "properties": {
        "type": {"enum": ["bar", "barh", "line", "area", "pie", "scatter", "histogram"]},
        "x": {
            **_NAME,
            "description": "Column of the categories (bar, pie), of the horizontal axis (line, area, "
            "scatter) or of the values (histogram).",
        },
        "y": {
            "type": "array",
            "items": _NAME,
            "maxItems": 6,
            "default": [],
            "description": "Numeric column(s): several make several series. None for a histogram, "
            "exactly one for a pie.",
        },
        "color": {**_NAME, "description": "A column whose values make one series each (with one `y`)."},
        "title": {"type": "string", "minLength": 1, "maxLength": 150},
        "x_label": {"type": "string", "maxLength": 100},
        "y_label": {"type": "string", "maxLength": 100},
        "stacked": {"type": "boolean", "default": False},
        "sort": {"enum": ["none", "x", "y_desc", "y_asc"], "default": "none"},
    },
    "required": ["type", "x", "title"],
    "additionalProperties": False,
}

CHART_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "tables": _TABLES,
        "sql": {**_SQL, "description": "The query whose result is drawn. One SELECT statement."},
        "spec": CHART_SPEC_SCHEMA,
        "s3_key": {
            "type": "string",
            "minLength": 1,
            "description": "Where to store the PNG. By default a charts folder next to the files.",
        },
    },
    "required": ["tables", "sql", "spec"],
    "additionalProperties": False,
}

CHART_PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "max_points": {
            "type": "integer",
            "minimum": 1,
            "maximum": 50_000,
            "default": ChartLimits().max_points,
            "description": "Rows of the query that are drawn.",
        }
    },
    "additionalProperties": False,
}

CHART_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string"},
        "width": {"type": "integer"},
        "height": {"type": "integer"},
        "truncated": {"type": "boolean", "description": "The query had more rows than were drawn."},
    },
    "required": ["s3_key", "width", "height", "truncated"],
}


def profile_key(source_key: str) -> str:
    """Where the profile of a file goes: `data/sales.xlsx` -> `data/tables/sales.xlsx/profile.json`. The
    Parquet of each sheet is in the same folder (0.parquet, 1.parquet...)."""
    folder, name = posixpath.split(source_key)
    return posixpath.join(folder, "tables", name, "profile.json")


def chart_key(first_profile_key: str, digest: str) -> str:
    """The default key of a chart: a `charts` folder next to the file, named after what was asked."""
    files = posixpath.dirname(posixpath.dirname(posixpath.dirname(first_profile_key)))
    return posixpath.join(files, "charts", f"{digest}.png")
