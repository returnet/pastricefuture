"""Find missed Maeil Sinbo financial pages, including dates with no price keywords."""

import sqlite3

from pipeline.bulk import DEFAULT, run


def complete(db, archive):
    existing = {
        tuple(r)
        for r in db.execute(
            "select replace(pub,'-',''),paper from article where paper='매일신보' and pos like '2면%'"
        )
    }
    seen = set()
    for key, day, paper, pos, title in archive.execute(
        """select id,pub,paper,pos,title from article where pub between '19180901' and '19240505' and paper='매일신보' and pos like '2면%' order by pub,case when title like '%期米%' or title like '%商%' or title like '%米%' then 0 else 1 end,pos like '2면 8단%' desc,id"""
    ):
        if (day, paper) in existing or day in seen:
            continue
        seen.add(day)
        pub = f"{day[:4]}-{day[4:6]}-{day[6:]}"
        db.execute(
            "insert or ignore into article values(?,?,?,?,?,?)",
            (key, pub, paper, pos, title, "누락 지면"),
        )
    db.commit()
    print("added", len(seen))


if __name__ == "__main__":
    with (
        sqlite3.connect(".cache/midu.sqlite") as db,
        sqlite3.connect("file:.cache/events/index.sqlite?mode=ro", uri=True) as archive,
    ):
        complete(db, archive)
        run(db, DEFAULT, 2, None, only="누락 지면")
