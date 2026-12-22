"""Export portable CSVs and an indexed local link to each cached primary source."""

import csv
import json
import sqlite3
import zipfile
from collections import Counter
from decimal import Decimal
from pathlib import Path

from pipeline import mods
from pipeline.catalog import read_release
from pipeline.export import rows as csv_rows
from pipeline.inventory import inventory

BASE = "https://www.nl.go.kr/newspaper/detail.do?content_id="


def safe(x):
    if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + x
    return x


def write(path, columns, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(columns)
        for r in rows:
            w.writerow([safe(x) for x in r])


def complete(q):
    if q.get("reported"):
        return None not in q["reported"]
    return len(q["sections"]) > 1 and None not in q["sections"]


def partial_candle(q):
    if q.get("reported"):
        return q["reported"].count(None) == 1
    size = len(q["sections"])
    observed = size - q["sections"].count(None)
    return 3 <= observed < size and 2 * observed >= size


def raw_prices(q):
    if q.get("reported"):
        first = q["kind"] in ("issue", "dispatch")
        for label, v in zip(
            ("시가", "고가", "저가", "종가"), q["reported"], strict=True
        ):
            if first and v is None:
                continue
            yield (
                "선한" if q["kind"] != "table" else None,
                "전장 제1절 시가" if first else "전장 " + label,
                1 if first else None,
                v,
                None,
                q["quality"] if v is not None else "hold",
            )
    elif q.get("sessions"):
        for k, name in enumerate(("당한", "중한", "선한")):
            for j, v in enumerate(q["sessions"][k]):
                yield (
                    name,
                    "전장 절별 가격",
                    j + 1,
                    v,
                    None,
                    "unread"
                    if v is None
                    else "reviewed"
                    if j + 1 in q.get("checked", {}).get(str(k), [])
                    else "machine"
                    if j + 1 in q.get("recovered", {}).get(str(k), [])
                    else q["quality"],
                )
    elif q.get("basis") == "first":
        for j, v in enumerate(q["sections"], 1):
            mark = "원 단위 생략" if j in q.get("abbreviated", []) else None
            yield (
                "선한",
                f"전장 제{j}절",
                j,
                v,
                q["raw"][2] if j == 1 else mark,
                q["quality"] if j == 1 else "machine" if v is not None else "unread",
            )
    else:
        sts = q.get("status", ["draft"] * 9)
        if q.get("basis") != "average":
            for k, name in enumerate(("당한", "중한", "선한")):
                yield name, "장입가격", None, q["ticks"][k], q["raw"][k], sts[k]
        for j, v in enumerate(q["sections"]):
            yield (
                None,
                "평균가격" if q.get("basis") == "average" else "공정가격",
                j + 1,
                v,
                q.get("readings", [None] * 9)[j + 3],
                sts[j + 3],
            )


def unit_audit(quotes):
    """Keep both OCR attempts, the reviewer's text and only the accepted value."""
    manual = {r["id"]: r for r in csv_rows("records/rechecked.csv")}
    for q in quotes:
        if not q.get("status"):
            continue
        key = q["id"]
        prices = q["ticks"] + q["sections"]
        records = [
            json.loads((Path(".cache") / folder / (key + "-2.json")).read_text())
            for folder in ("ocr", "second")
        ]
        if any(r["hash"] != q["hash"] for r in records):
            raise ValueError("OCR source differs from the released page " + key)
        for j, (status, value) in enumerate(zip(q["status"], prices, strict=True)):
            if j < 3:
                col = "當中先"[j] + "限"
                field = ("near", "middle", "far")[j]
                original = [
                    " / ".join(
                        v["text"] for v in r["settle"] if v["text"].startswith(col)
                    )
                    for r in records
                ]
            else:
                col = str(j - 2) + "절"
                field = "s" + str(j - 2)
                original = [r["sections"][j - 3]["text"] for r in records]
            yield [
                key,
                q["date"],
                col,
                *original,
                manual.get(key, {}).get(field),
                q["readings"][j],
                status,
                None if value is None else Decimal(value) / 1000,
                BASE + key,
            ]


def export(db, public, out):
    out.mkdir(exist_ok=True, parents=True)
    release, data = read_release(public / "data")
    index = {r[0]: r for r in data["news"]}
    articles = db.execute("""select a.id,a.pub,a.paper,a.pos,a.title,a.category,e.page,s.hash,e.polygon,s.verified
      from article a left join evidence e on a.id=e.id left join scans s on e.path=s.path order by pub,a.id""").fetchall()
    write(
        out / "articles.csv",
        [
            "기사ID",
            "발행일",
            "신문",
            "인쇄 지면",
            "표제",
            "분류",
            "뷰어 면",
            "지면 해시",
            "영역 꼭짓점",
            "해시 확인",
            "원문",
        ],
        ([*a, BASE + a[0]] for a in articles),
    )
    embedded = json.dumps(articles, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    template = Path("scripts/archive.html").read_text()
    (out.parent / "archive.html").write_text(template.replace("__DATA__", embedded))
    checked_units = list(unit_audit(data["quotes"]))
    write(
        out / "unit-review.csv",
        [
            "기사ID",
            "거래일",
            "열",
            "1차 OCR",
            "2차 OCR",
            "재검토 표기",
            "채택 근거 표기",
            "판정",
            "당시 원",
            "원문",
        ],
        checked_units,
    )
    write(
        out / "merged.csv",
        [
            "기준일",
            "날짜 기준",
            "기사ID",
            "발행일",
            "대조 기사ID",
            "연결 판정",
            "보완 절",
            "보류 절",
            *[str(i) + "절(원)" for i in range(1, 11)],
            "원문 시가",
            "원문 고가",
            "원문 저가",
            "원문 종가",
            "거래량(석)",
            "거래량 판정",
            "원문",
            "대조 원문",
        ],
        (
            [
                q["date"],
                q["axis"],
                q["id"],
                index[q["id"]][1],
                q.get("peer"),
                q.get("match"),
                " ".join(map(str, q.get("added", []))),
                " ".join(map(str, q.get("disputed", []))),
                *[
                    None if n is None else Decimal(n) / 1000
                    for n in q["sections"]
                    + [None] * (10 - len(q["sections"]))
                    + q.get("reported", [None] * 4)
                ],
                q["volume"],
                q.get("turnover"),
                BASE + q["id"],
                BASE + q["peer"] if q.get("peer") else None,
            ]
            for q in data["merged"]
        ),
    )
    prices = []
    volumes = []
    counts = Counter()
    coverage = Counter()
    compared = {
        (r["source"], r["contract"]) for r in csv_rows("records/comparison.csv")
    }
    for q in data["quotes"] + data["first"]:
        key = q["id"]
        pub, paper = index[key][1:3]
        common = [
            key,
            paper,
            pub,
            "발행일" if q.get("basis") == "publication" else "거래일",
            q["date"],
            q.get("trade") or (q["date"] if q.get("basis") != "publication" else None),
        ]
        for contract, kind, j, v, raw, status in raw_prices(q):
            if (key, contract) in compared and q.get("other") and v is not None:
                status = "cross_read"
            if v is not None:
                counts[paper] += 1
                coverage[status] += 1
            prices.append(
                [
                    *common,
                    contract,
                    kind,
                    j,
                    None if v is None else Decimal(v) / 1000,
                    raw,
                    status,
                    BASE + key,
                    q["hash"],
                    json.dumps(q.get("parts", q["rect"])),
                ]
            )
        if q.get("volume") is not None:
            volumes.append(
                [
                    *common,
                    q["volume"],
                    q.get("volumeRaw"),
                    BASE + key,
                    q["hash"],
                    json.dumps(q.get("volumeRect", q["rect"])),
                    q.get("volumeMethod", "draft"),
                ]
            )
    columns = ["기사ID", "신문", "발행일", "차트 기준", "표시일", "거래일"]
    write(
        out / "prices.csv",
        columns
        + [
            "월물",
            "구분",
            "절",
            "당시 원",
            "판독 표기",
            "판정",
            "원문",
            "지면 해시",
            "영역 좌표",
        ],
        prices,
    )
    write(
        out / "volume.csv",
        columns
        + ["거래량(석)", "원문 표기", "원문", "지면 해시", "영역 좌표", "판독 근거"],
        volumes,
    )
    write(
        out / "events.csv",
        [
            "기사ID",
            "발행일",
            "분류",
            "신문",
            "지면",
            "제목",
            "원제",
            "요약",
            "근거",
            "원문",
            "차트 표시일",
        ],
        (
            [
                r[k]
                for k in [
                    "id",
                    "date",
                    "category",
                    "paper",
                    "position",
                    "title",
                    "original",
                    "summary",
                    "basis",
                    "url",
                ]
            ]
            + [r.get("chartDate", r["date"])]
            for r in data["events"]
        ),
    )
    write(
        out / "commentary.csv",
        ["기사ID", "거래일", "월물", "구간", "가격(원)", "원문 표기", "성격", "원문"],
        (
            [
                r["id"],
                r["date"],
                r["contract"],
                r["section"],
                r["ticks"] / 1000 if r["ticks"] is not None else None,
                r["raw"],
                r["kind"],
                BASE + r["id"],
            ]
            for r in data["notes"]
        ),
    )
    checked = {a[7] for a in articles if a[9]}
    pending = [a for a in articles if not a[9]]
    # An issue index may include another page for which we do not have a scan.
    # Export only the candidate coordinates. Never use its neighbour's image.
    hints = {}
    details = {}
    for a in pending:
        xml = mods.OUT / (a[0] + ".xml")
        if xml.is_file() and xml.stat().st_size:
            details[a[0]] = mods.parse(xml.read_bytes(), a[0], a[1], a[3], a[4])
        for (path,) in db.execute(
            """select distinct e.path from article a join evidence e using(id)
                    where a.paper=? and a.pub=?""",
            (a[2], a[1]),
        ):
            f = Path(".cache/pages") / (path + ".json")
            if f.exists():
                mark = json.loads(f.read_text()).get("areas", {}).get(a[0])
                if mark:
                    hints[a[0]] = [mark[0], json.dumps(mark[1]), path]
                    break
    write(
        out / "pending.csv",
        [
            "기사ID",
            "발행일",
            "신문",
            "인쇄 지면",
            "표제",
            "분류",
            "원문",
            "뷰어 면 후보",
            "목차 좌표(대조 전)",
            "참조 목차 ID",
            "MODS 호수",
            "기사 UCI",
            "MODS 원문",
        ],
        (
            [
                *a[:6],
                BASE + a[0],
                *hints.get(a[0], [None] * 3),
                *details.get(a[0], [None] * 2),
                mods.BASE + a[0],
            ]
            for a in pending
        ),
    )

    openings = {index[q["id"]][1]: q["sections"][0] for q in data["first"]}
    comparable = [
        q
        for q in data["quotes"]
        if q.get("sessions") and q["sections"][0] and q["date"] in openings
    ]
    stats = {
        "release": release,
        "articles": len(articles),
        "located": sum(a[7] is not None for a in articles),
        "verified_pages": len(checked),
        "located_verified": sum(bool(a[9]) for a in articles),
        "pending": len(pending),
        "pending_with_hint": len(hints),
        "pending_with_mods": len(details),
        "unit_review_rows": len(checked_units),
        "first_publication_pairs": len(comparable),
        "first_publication_matches": sum(
            q["sections"][0] == openings[q["date"]] for q in comparable
        ),
        "observed_prices": sum(counts.values()),
        "complete_candles": sum(complete(q) for q in data["quotes"]),
        "quoted_by_newspaper": counts,
        "reading_status": coverage,
        "volumes": len(volumes),
        "events": len(data["events"]),
        "merged_rows": len(data["merged"]),
        "merged_volumes": sum(q["volume"] is not None for q in data["merged"]),
        "merged_candles": sum(complete(q) or partial_candle(q) for q in data["merged"]),
        "chart_rows": len(data["quotes"]),
        "first_rows": len(data["first"]),
        "keijo_candles": sum(
            len(q["sections"]) == 10 and complete(q) for q in data["first"]
        ),
        "partial_candles": sum(partial_candle(q) for q in data["quotes"]),
        "keijo_partial_candles": sum(partial_candle(q) for q in data["first"]),
        "partial": sum(not complete(q) for q in data["quotes"]),
    }
    (out / "summary.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2))
    (
        out / "README.txt"
    ).write_text("""인천 미두 시세 복원 · 국립중앙도서관 대한민국 신문아카이브
데이터 활용은 각 원출처의 이용 정책을 따릅니다.
직접 구축한 연구 데이터는 CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ 적용. 원자료와 외부 인용물 제외.
Afirework, 인천 미두 시세록 https://www.afire.work/research/pastricefuture/ 및 변경 사항을 표시해 주세요.
기사 메타데이터 · 공공누리 제1유형(출처 표시) https://www.nl.go.kr/newspaper/dataset.do
이미지 출처: 국립중앙도서관
고신문 이미지 재사용 시 위 문구로 출처를 표시해 주세요. https://www.nl.go.kr/newspaper/introduce.do
금액은 당시 원(圓) 단위이며 1원은 100전(錢)이다. 숫자가 없는 칸은 결측 또는 보류다. 빈칸을 0으로 읽지 않는다.
merged.csv는 통합 차트의 날짜별 관측이다. trade는 거래일, publication은 발행일이다. aligned는 절별 대조, opening은 제1절만 일치한 잠정 연결이다. date와 price는 연결을 보류하고 경성일보만 쓴다.
거래량의 both는 일치, reread는 재판독 일치, chosen은 조선신문, keijo는 경성일보, conflict는 불일치 보류다. 합산 시 volume.csv와 중복되지 않도록 주의한다.
prices.csv의 한 행은 한 월물 가격, 전장의 시·고·저·종 중 한 값 또는 한 절의 관측이다. 다른 월물이나 다른 절의 값을 같은 가격으로 합산하지 않는다.
차트에서 절반 이상이면서 최소 세 절을 확인한 불완전한 표는 부분 캔들로 표시한다. 첫값·고점·저점·끝값은 확인한 관측 범위에 한정한다. 결측 칸은 추정하지 않는다.
조선신문 가격은 발행일 기준이다. 거래일을 확인한 경우에만 거래일을 별도로 남겼다. 경성일보는 표제 거래일의 선한 전장 표에서 읽힌 절만 기록한다. 약식 표기는 같은 줄의 원 단위를 적용한다.
volume.csv는 같은 표의 거래량(出來高)을 석 단위로 한 번만 기록한다. 다른 신문에서 같은 거래를 보도할 수 있어 신문 간에 합산하지 않는다.
volume-validation.csv의 before는 직전판, after는 가림 검증 전 고정한 전사, validation은 별도 판독, released는 사후 정정을 반영한 공개값이다. 수량은 석 단위이며 보류는 일치로 세지 않는다.
paired는 두 신문의 같은 발행일에 판독값이 일치한 경우, digits는 숫자열·자릿수 판독이 일치한 경우, review는 지면 재판독, draft는 기존 전사다. 모두 독립 검수 전이다.
unit-review.csv는 매일신보의 두 OCR 결과와 재검토를 나란히 기록했다. 판독 문자열에는 오류가 남아 있다. 차트에 사용한 값은 당시 원 열에서 확인할 수 있다.
□는 손상되거나 읽지 못한 글자, ?는 보류, ·는 판독기 공백이다. 월물 표지 자체를 읽지 못한 경우 첫 두 OCR 열이 비어 있을 수 있다.
cross_read는 1925년 9월 15일자 조선신문에서 경성일보와 대조한 두 월물의 전장 가격이다.
contract_scan은 월물 표지를 다시 탐색한 후 두 판독기의 숫자와 단위가 일치하고 같은 표와 인접 시세를 통과한 값이다.
machine, printed는 자동 판독, unit_context는 숫자를 유지한 단위 문맥 복원, reread는 재판독, draft는 초벌 전사다. 모두 연구용이며 미확정이다.
anomaly, unread, hold, conflict, isolated, unit_review 등은 가격을 내보내지 않은 상태다.
pending.csv에는 원본과 기사 위치를 연결하지 못한 건을 넣었다. 같은 호 목차에서 가져온 좌표 후보는 실물 대조 전이다.
articles.csv는 후보 지면과 이벤트 서지다. 지면 해시는 로컬 .cache/pages/<해시>.jpg와 연결된다. 좌표는 원본 이미지 기준 픽셀 단위다.
events.csv의 본문 확인 여부는 근거 열에 표시한다. 기사 날짜는 발행일이다. 시장 전환 관련 두 기사는 마지막 시세일을 차트 표시일로 쓴다. 연도별 자료와 판독 가능성에 차이가 있으므로 기사 수를 시장 활동 지표로 쓰지 않는다.
""")
    with zipfile.ZipFile(
        out.parent / "midu-data.zip", "w", compression=zipfile.ZIP_DEFLATED
    ) as z:
        z.write("records/volume-validation.csv", "volume-validation.csv")
        for p in sorted(out.iterdir()):
            if p.name in {
                "summary.json",
                "README.txt",
                "articles.csv",
                "pending.csv",
                "prices.csv",
                "merged.csv",
                "volume.csv",
                "unit-review.csv",
                "commentary.csv",
                "events.csv",
            }:
                z.write(p, p.name)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    with sqlite3.connect(".cache/midu.sqlite", timeout=60) as db:
        inventory(db, verify=True)
        export(db, Path("public"), Path("artifacts/data"))
