import pathlib
import sqlite3
import sys

import pytest

pytest.importorskip("pandas")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from guarded_task1 import guard  # noqa: E402

JOIN = 'SELECT "T1"."state" AS "a_state", "T2"."n" AS "b_n" FROM "a" AS "T1" INNER JOIN "b" AS "T2" ON "T1"."state" = "T2"."state"'


def test_a_join_is_counted_before_it_is_loaded():
    db = sqlite3.connect(":memory:")
    db.execute("create table a (state)")
    db.execute("create table b (state, n)")
    db.executemany("insert into a values (?)", [("TH",)] * 30)
    db.executemany("insert into b values (?, ?)", [("TH", i) for i in range(20)])  # 30 x 20 = 600 rows, 1,200 cells
    loaded = []
    read = guard(lambda sql, connection: loaded.append(sql) or "table", max_cells=1200)
    assert read(JOIN, db) == "table" and len(loaded) == 1
    with pytest.raises(ValueError, match="join too big: more than 599 rows with 2 columns"):
        guard(lambda *_: loaded.append("must not load"), max_cells=1199)(JOIN, db)
    assert len(loaded) == 1
