from datetime import date
from typing import Any

from sqlalchemy import Date
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.elements import ColumnElement


class AddDays(ColumnElement[date]):
    """Biểu thức cộng số ngày vào cột Date tương thích cả PostgreSQL và SQLite."""

    type = Date()
    inherit_cache = True

    def __init__(self, base_date: ColumnElement[date], days: ColumnElement[int]) -> None:
        self.base_date = base_date
        self.days = days


@compiles(AddDays, "postgresql")
def _compile_add_days_postgresql(element: AddDays, compiler: Any, **kw: Any) -> str:
    base_sql = compiler.process(element.base_date, **kw)
    days_sql = compiler.process(element.days, **kw)
    return f"({base_sql} + ({days_sql}))"


@compiles(AddDays, "sqlite")
def _compile_add_days_sqlite(element: AddDays, compiler: Any, **kw: Any) -> str:
    base_sql = compiler.process(element.base_date, **kw)
    days_sql = compiler.process(element.days, **kw)
    return f"date({base_sql}, '+' || ({days_sql}) || ' days')"
