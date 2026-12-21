import collections
import json
import re
import sqlite3
from pathlib import Path


def main():
    d = sqlite3.connect("file:.cache/events/index.sqlite?mode=ro", uri=True)
    db = sqlite3.connect(".cache/midu.sqlite")
    keys = set()
    ids = set()
    for key, pub, paper, pos in db.execute("select id,pub,paper,pos from article"):
        keys.add((pub.replace("-", ""), paper, pos.split("면")[0]))
        ids.add(key)
    pat = re.compile(
        "仁川.{0,3}(期米|米豆|米取|正米取|米期|期市)|인천.{0,3}(기미|미두)|朝取期|帳入價|仁取期|米豆取引|仁川取引|인천취인|인천미취|인천미두|仁米期|인천기미"
    )
    groups = collections.defaultdict(list)
    for key, pub, paper, pos, title, sub, s in d.execute(
        """select id,pub,paper,pos,title,sub,search from article where pub between '19160101' and '19401231' and (search like '%仁川%' or search like '%인천%' or search like '%朝取%' or search like '%米豆%' or search like '%仁取%' or search like '%帳入%' or search like '%仁米%' or (paper='매일신보' and pos like '2면%' and pub between '19180101' and '19240731' and (search like '%商況%' or search like '%株式%' or search like '%現株%' or search like '%商况%')))"""
    ):
        if (
            key in ids
            or not re.fullmatch(r"CNTS-\d+", key)
            or not re.match("^[0-9]+면", pos)
        ):
            continue
        if "광고" in title or "廣告" in title:
            continue
        k = (pub, paper, pos.split("면")[0])
        if k in keys:
            continue
        if pat.search(s.replace(" ", "")):
            cat = "시장 관련"
        elif (
            paper == "매일신보"
            and pos.startswith("2면")
            and "19180101" <= pub < "19240801"
            and re.search("商況|株式|現株|商况", s)
        ):
            cat = "추가 경제면"
        else:
            continue
        groups[k].append(
            (key, pub[:4] + "-" + pub[4:6] + "-" + pub[6:], paper, pos, title, cat)
        )
    print(
        len(groups),
        collections.Counter(k[1] for k in groups),
        collections.Counter(g[0][5] for g in groups.values()),
    )
    Path(".cache/extgroups.json").write_text(
        json.dumps(list(groups.values()), ensure_ascii=False)
    )


if __name__ == "__main__":
    main()
