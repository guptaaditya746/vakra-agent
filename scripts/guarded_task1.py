"""Start VAKRA's task 1 server, but refuse a table join that is too big for the memory.

Before each task 1 question, VAKRA loads one joined table as a whole. A join on a weak key such as the US state pairs
every college with every row of its state: 3,798 and 84,942 rows become 6.7 million. VAKRA has no limit for this step,
so one such question can block a run. Here it becomes one failed question with a reason, and the server keeps working.
Used by scripts/local_servers.py; VAKRA's code is not changed.
"""
import os
import runpy

import pandas

MAX_CELLS = int(os.environ.get("MAX_JOIN_CELLS", 100_000_000))


def guard(read, max_cells=MAX_CELLS):
    """Wrap pandas.read_sql_query: count first (never further than the limit), then load."""
    def checked(sql, connection, *args, **kwargs):
        if " JOIN " in str(sql):
            columns = len(connection.execute(f"SELECT * FROM ({sql}) LIMIT 0").description)
            rows = max_cells // columns
            if connection.execute(f"SELECT count(*) FROM (SELECT 1 {sql[sql.index(' FROM '):]} LIMIT {rows + 1})").fetchone()[0] > rows:
                raise ValueError(f"join too big: more than {rows} rows with {columns} columns")
        return read(sql, connection, *args, **kwargs)
    return checked


if __name__ == "__main__":
    pandas.read_sql_query = guard(pandas.read_sql_query)
    runpy.run_module("environment.m3.python_tools.mcp", run_name="__main__", alter_sys=True)
