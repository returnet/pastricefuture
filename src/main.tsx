import { useState, useEffect, useRef, useMemo } from "react";
import { createRoot } from "react-dom/client";
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Download,
  Expand,
  ChartCandlestick,
  ChartSpline,
  ChartNoAxesColumn,
  ChartScatter,
  BookOpenText,
  Info,
  X,
  Play,
  Pause,
  ArrowUpRight,
  ArrowDownRight,
  ChartLine,
  Newspaper,
} from "lucide-react";
import { Plot } from "./Plot";
import { Archive } from "./Archive";
import {
  asset,
  candle,
  lastSection,
  colors,
  price,
  metric,
  load,
  csv,
  pretty,
  names,
  original,
  type Dataset,
} from "./data";
import "./style.css";

function CandleRow({ q }: { q: Dataset["quotes"][number] }) {
  const bar = candle(q),
    point = lastSection(q);
  return bar ? (
    <>
      {[bar.open, bar.high, bar.low, bar.close].map((v, k) => (
        <span key={k}>{price(v)}</span>
      ))}
    </>
  ) : (
    <span className="dot">
      {point ? "● " + point.step + "절 " + price(point.value) : "—"}
    </span>
  );
}
function App({ data }: { data: Dataset }) {
  const { quotes: rows, news } = data;
  const total = rows.length;
  const initial = rows.findIndex((r) => r.date === location.hash.slice(1, 11));
  const [i, select] = useState(initial < 0 ? total - 1 : initial);
  const [candles, setCandles] = useState(location.hash.endsWith("-bars"));
  const [archive, switchTab] = useState(location.hash === "#news");
  const [shown, show] = useState([true, true, true]),
    [points, dots] = useState(false),
    [ma, avg] = useState(false),
    [volume, vol] = useState(true);
  const [replay, setReplay] = useState(false),
    [play, setPlay] = useState(false);
  const [modal, setModal] = useState(""),
    dialog = useRef<HTMLDialogElement>(null);
  const [tab, detail] = useState("근거 지면");
  const byId = useMemo(() => new Map(news.map((a) => [a[0], a])), [news]);
  const row = rows[i],
    article = byId.get(row.id)!;
  const notes = data.notes.filter((n) => n.id === row.id);
  const visible = useMemo(
    () => (replay ? rows.slice(0, i + 1) : rows),
    [rows, replay, i],
  );
  const kActive = shown[2] ? 2 : shown[1] ? 1 : 0;
  const bar = candle(row);
  const last = lastSection(row);
  const far = candles ? (last?.value ?? null) : row.ticks[kActive];
  const prev = candles
    ? bar && i > 0
      ? candle(rows[i - 1])?.close
      : null
    : rows[i - 1]?.ticks[kActive];
  const change = prev != null && far != null ? metric([prev, far], 3) : null;
  const day = i.toString();
  useEffect(() => {
    history.replaceState(
      null,
      "",
      archive ? "#news" : "#" + row.date + (candles ? "-bars" : ""),
    );
  }, [row, archive, candles]);
  useEffect(() => {
    if (modal) dialog.current?.showModal();
    else dialog.current?.close();
  }, [modal]);
  useEffect(() => {
    if (!play) return;
    if (i === total - 1) {
      setPlay(false);
      return;
    }
    const id = setTimeout(() => select(i + 1), 1350);
    return () => clearTimeout(id);
  }, [i, play, total]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        modal ||
        archive ||
        e.altKey ||
        e.metaKey ||
        e.ctrlKey ||
        e.target instanceof HTMLInputElement
      )
        return;
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        setPlay(false);
        select(
          Math.max(
            0,
            Math.min(total - 1, i + (e.key === "ArrowLeft" ? -1 : 1)),
          ),
        );
      }
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [i, archive, modal, total]);
  function download() {
    if (candles) {
      csv("인천미두_전장5절_초벌", [
        [
          "표 기준일",
          "발행일",
          "1절",
          "2절",
          "3절",
          "4절",
          "5절",
          "시",
          "고",
          "저",
          "종",
          "보조점 절",
          "보조점 가격",
          "지면 출처",
        ],
        ...visible.map((q) => {
          const b = candle(q),
            point = b ? null : lastSection(q);
          return [
            q.date,
            byId.get(q.id)![1],
            ...q.sections.map((n) => (n === null ? null : price(n))),
            ...(b
              ? [b.open, b.high, b.low, b.close].map(price)
              : [null, null, null, null]),
            point?.step ?? null,
            point?.value != null ? price(point.value) : null,
            original(q.id),
          ];
        }),
      ]);
      return;
    }

    csv("인천미두_장입가격_초벌", [
      [
        "표 기준일",
        "발행일",
        "당한(원)",
        "중한(원)",
        "선한(원)",
        "거래량(석)",
        "상태",
        "지면 출처",
      ],
      ...visible.map((q) => [
        q.date,
        byId.get(q.id)![1],
        ...q.ticks.map((v) => (v == null ? null : price(v))),
        q.volume,
        "초벌 판독",
        original(q.id),
      ]),
    ]);
  }
  function nav(n: number) {
    setPlay(false);
    select(n);
  }
  function charts(n: number) {
    nav(n);
    switchTab(false);
    window.scrollTo(0, 0);
  }
  function timeline() {
    setReplay(!replay);
    setPlay(!replay);
    select(replay ? total - 1 : 0);
  }
  const control = (
    <div className="step">
      <button
        aria-label="이전 거래일"
        disabled={i === 0}
        onClick={() => nav(i - 1)}
      >
        <ChevronLeft />
      </button>
      <strong>{pretty(row.date)}</strong>
      <button
        aria-label="다음 거래일"
        disabled={i === total - 1}
        onClick={() => nav(i + 1)}
      >
        <ChevronRight />
      </button>
    </div>
  );
  return (
    <>
      <header>
        <div className="brand">
          <img src={asset("/seal.svg")} alt="" />
          인천 미두 시세록
        </div>
        <nav>
          <button className={!archive ? "on" : ""} onClick={() => charts(i)}>
            <ChartLine />
            시세 차트
          </button>
          <button
            className={archive ? "on" : ""}
            onClick={() => {
              switchTab(true);
              setPlay(false);
              setReplay(false);
            }}
          >
            <Newspaper />
            기사 색인
          </button>
        </nav>
        <div className="actions">
          <button
            onClick={() => {
              setPlay(false);
              setModal("about");
            }}
            title="자료 안내"
          >
            <Info />
            <span>자료 안내</span>
          </button>
          {!archive && (
            <button
              className="dark"
              onClick={download}
              aria-label="시세 CSV 저장"
            >
              <Download />
              <span>CSV 저장</span>
            </button>
          )}
        </div>
      </header>
      {archive ? (
        <Archive data={data} open={charts} />
      ) : (
        <main className="desk">
          <section className="market">
            <div className="heading">
              <div>
                <div className="eyebrow">
                  仁川期米 <span /> 매일신보 · 1919년 12월
                </div>
                <div className="title">
                  <h1>인천 미두</h1>
                  <span>
                    {candles
                      ? "전장 공정가격 · " +
                        (last ? last.step + "절" : "미기재")
                      : names[kActive] + " 장입가격"}
                  </span>
                  <button
                    aria-label="가격 설명"
                    onClick={() => {
                      setPlay(false);
                      setModal("about");
                    }}
                  >
                    <Info size={15} />
                  </button>
                </div>
                <div className="quote">
                  <strong>{price(far)}</strong>원{" "}
                  {change != null && (
                    <span className={change >= 0 ? "rise" : "fall"}>
                      {change >= 0 ? <ArrowUpRight /> : <ArrowDownRight />}
                      {change >= 0 ? "+" : ""}
                      {((far! - prev!) / 1000).toFixed(2)} (
                      {change >= 0 ? "+" : ""}
                      {change.toFixed(2)}%)
                    </span>
                  )}
                </div>
              </div>
              <div className="rightDate">
                {control}
                <small>
                  {change == null ? "비교값 없음" : "직전 관측일 대비"} · 전장
                </small>
              </div>
            </div>
            <div className="tools">
              <div className="segment">
                <button
                  title="라인 차트"
                  aria-label="라인 차트"
                  aria-pressed={!points && !candles}
                  onClick={() => {
                    dots(false);
                    setCandles(false);
                  }}
                >
                  <ChartLine />
                </button>
                <button
                  aria-label="캔들 차트"
                  title="전장 공정가격 5절 캔들"
                  aria-pressed={candles}
                  onClick={() => {
                    setCandles(true);
                    dots(false);
                  }}
                >
                  <ChartCandlestick />
                </button>
                <button
                  aria-label="점 차트"
                  title="점 차트"
                  aria-pressed={points}
                  onClick={() => {
                    dots(true);
                    setCandles(false);
                  }}
                >
                  <ChartScatter />
                </button>
              </div>
              <button
                aria-pressed={ma}
                disabled={!candles && !shown[2]}
                onClick={() => avg(!ma)}
                title={
                  candles
                    ? "완전한 3개 관측일의 제5절 이동평균"
                    : "선한 장입가격 3개 관측치 이동평균"
                }
              >
                <ChartSpline />
                이동평균
              </button>
              <button aria-pressed={volume} onClick={() => vol(!volume)}>
                <ChartNoAxesColumn />
                거래량
              </button>
              <button
                className="replay"
                aria-pressed={replay}
                onClick={timeline}
              >
                <Play size={15} />
                {replay ? "재생 종료" : "리플레이"}
              </button>
            </div>
            {candles ? (
              <div className="legend bars">
                {bar ? (
                  <>
                    {["시", "고", "저", "종"].map((s, k) => (
                      <span key={s}>
                        {s}{" "}
                        <b>
                          {price([bar.open, bar.high, bar.low, bar.close][k])}
                        </b>
                      </span>
                    ))}
                  </>
                ) : (
                  <span>
                    {last
                      ? "제" +
                        last.step +
                        "절 " +
                        price(last.value) +
                        "원 · 일부 절 판독 보류"
                      : "판독값 없음"}
                  </span>
                )}
                <small>
                  <i /> 일부 판독
                </small>
                {ma && <small>MA 3</small>}
              </div>
            ) : (
              <div className="legend">
                {[2, 1, 0].map((k) => (
                  <button
                    key={k}
                    aria-pressed={shown[k]}
                    onClick={() => {
                      if (shown[k] && shown.filter(Boolean).length === 1)
                        return;
                      show(shown.map((v, j) => (j === k ? !v : v)));
                      if (k === 2) avg(false);
                    }}
                  >
                    <i style={{ background: shown[k] ? colors[k] : "#ccc" }} />
                    {names[k]} <b>{price(row.ticks[k])}</b>
                  </button>
                ))}
                {ma && <small>선한 MA 3</small>}
              </div>
            )}
            <Plot
              candles={candles}
              replay={replay}
              rows={visible}
              chosen={i}
              shown={shown}
              points={points}
              volume={volume}
              ma={ma}
              select={nav}
            />
            <div className="timebar">
              {replay ? (
                <>
                  <button
                    aria-label={play ? "일시 정지" : "재생"}
                    onClick={() => {
                      if (i === total - 1) select(0);
                      setPlay(!play);
                    }}
                  >
                    {play ? <Pause /> : <Play />}
                  </button>
                  <b>발행 {pretty(article[1])}</b>
                </>
              ) : (
                <span>12.01</span>
              )}
              <input
                aria-label="관측일 선택"
                type="range"
                value={day}
                min="0"
                max={total - 1}
                onChange={(e) => nav(+e.target.value)}
              />
              <span>{replay ? i + 1 + " / " + total : "12.26"}</span>
            </div>
            <div className="footnote">
              <span>관측 {visible.length}일</span>
              {candles
                ? "전장 1~5절 공정가격의 요약입니다. 일부 절이 빠진 날은 마지막으로 읽힌 가격을 점으로 표시합니다."
                : "표에 실린 월물별 장입가격입니다. 선은 관측 순서를 나타냅니다."}
            </div>
          </section>
          <aside>
            <div className="sidehead">
              <h2>
                <BookOpenText />
                사료 대조
              </h2>
              <button
                className="draft"
                onClick={() => {
                  setPlay(false);
                  setModal("about");
                }}
              >
                초벌 판독
              </button>
            </div>
            <div className="sidetabs">
              {["근거 지면", "가격표"].map((t) => (
                <button
                  className={tab === t ? "on" : ""}
                  key={t}
                  onClick={() => detail(t)}
                >
                  {t}
                </button>
              ))}
            </div>
            {tab === "근거 지면" ? (
              <div className="proof">
                <div className="paper">
                  <strong>{article[2]}</strong>
                  <span>
                    {pretty(article[1])} 발행 · {article[3].split(" ")[0]}
                  </span>
                </div>
                <button
                  className="scan"
                  aria-label="지면 확대"
                  onClick={() => {
                    setPlay(false);
                    setModal("image");
                  }}
                >
                  <img
                    alt={row.date + " 장입가격·공정가격·거래량 원문"}
                    key={row.id}
                    src={asset("/" + row.image)}
                  />
                  <span>
                    <Expand size={17} />
                  </span>
                </button>
                <small className="credit">이미지 출처: 국립중앙도서관</small>
                <div className="reading">
                  <div className="date">
                    <strong>{pretty(row.date)} 전장</strong>
                    <span>{candles ? "公定價格" : "帳入價格"}</span>
                  </div>
                  {candles
                    ? row.sections.map((v, k) => (
                        <div key={k}>
                          제{k + 1}절
                          <span>
                            {v === null
                              ? "판독 보류"
                              : !bar && k + 1 === last?.step
                                ? "● 차트 표시"
                                : ""}
                          </span>
                          <b>
                            {price(v)}
                            {v == null ? "" : "원"}
                          </b>
                        </div>
                      ))
                    : [0, 1, 2].map((k) => (
                        <div key={k}>
                          <i style={{ background: colors[k] }} />
                          {names[k]}
                          <span>{row.raw[k] || "미기재"}</span>
                          <b>
                            {price(row.ticks[k])}
                            {row.ticks[k] != null ? "원" : ""}
                          </b>
                        </div>
                      ))}
                  <div>
                    <span>거래량</span>
                    <b>{row.volume?.toLocaleString() ?? "—"} 석</b>
                  </div>
                </div>
                <a
                  className="source"
                  target="_blank"
                  rel="noreferrer"
                  href={original(row.id)}
                >
                  신문아카이브 원문 열기 <ExternalLink />
                </a>
                {notes.length > 0 && (
                  <div className="notes">
                    <strong>같은 지면의 시황 · {pretty(notes[0].date)}</strong>
                    {notes.map((n) => (
                      <p key={n.section + n.contract}>
                        {n.section} {n.contract} ·{" "}
                        {n.ticks === null
                          ? "거래 불성립"
                          : price(n.ticks) + "원"}{" "}
                        <small>{n.raw}</small>
                      </p>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className={candles ? "gridtable ohlc" : "gridtable"}>
                <div>
                  <span>거래일</span>
                  {(candles ? ["시", "고", "저", "종"] : names).map((n) => (
                    <span key={n}>{n}</span>
                  ))}
                </div>
                {visible.map((q, j) => (
                  <button
                    aria-pressed={i === j}
                    key={q.date}
                    onClick={() => nav(j)}
                  >
                    <span>{pretty(q.date).slice(5)}</span>
                    {candles ? (
                      <CandleRow q={q} />
                    ) : (
                      q.ticks.map((v, k) => <span key={k}>{price(v)}</span>)
                    )}
                  </button>
                ))}
                <small>단위 원 · 미기재와 판독 보류는 빈 값으로 표시</small>
              </div>
            )}
          </aside>
        </main>
      )}
      <footer>
        <span>
          국립중앙도서관 대한민국 신문아카이브 · 데이터{" "}
          {data.release.slice(0, 8)}
        </span>
        <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">
          TradingView Lightweight Charts™ Copyright (с) 2025 TradingView, Inc.
        </a>
      </footer>
      <dialog
        ref={dialog}
        onClose={() => setModal("")}
        onClick={(e) => {
          if (e.target === e.currentTarget) e.currentTarget.close();
        }}
      >
        <div className="modalhead">
          <strong>
            {modal === "about"
              ? "자료 안내"
              : pretty(row.date) + " · 매일신보 지면"}
          </strong>
          <button aria-label="닫기" onClick={() => setModal("")}>
            <X />
          </button>
        </div>
        {modal === "about" ? (
          <div className="info">
            <h3>무엇을 보여주나요?</h3>
            <p>
              1919년 12월 매일신보 2면 ‘帳入價格’ 표를 읽어 옮긴 시제품입니다.
              당한·중한·선한은 원문 순서대로 가까운 월물부터 표시합니다. 실제
              결제월은 아직 대조 중입니다.
            </p>
            <p>
              라인과 점 차트는 월물별 장입가격입니다. 캔들은 원문에 월물이
              명시되지 않은 전장 공정가격 5개를 요약합니다. 시·종은 각각 1절과
              5절, 고·저는 다섯 값의 최댓값과 최솟값입니다. 일부만 읽힌 날에는
              마지막으로 읽힌 절의 가격 하나만 점으로 표시합니다. 일봉 종가로
              해석하지 마세요. 거래량은 표 전체의 ‘出來高’를 석 단위로
              옮겼습니다.
            </p>
            <h3>어떻게 읽나요?</h3>
            <p>
              점을 클릭하거나 좌우 키로 날짜를 선택하세요. 선은 관측된 날짜만
              이어 주고, 누락된 월물 값은 연결하지 않습니다. 이동평균은 선한
              장입가격 또는 캔들의 제5절 가격에 연속 3개 관측값을 사용합니다.
              리플레이는 신문 발행 순서로 표를 공개합니다.
            </p>
            <h3>초벌 판독</h3>
            <p>
              독립 검수가 끝나지 않아 오독 가능성이 있습니다. □는 판독 보류,
              ……는 원문 점선입니다. 같은 지면의 시황 기사와 표는 거래일이 다를
              수 있습니다. 기사 색인은 시세 관련 후보입니다.
            </p>
            <a
              href="https://www.nl.go.kr/newspaper/dataset.do"
              target="_blank"
              rel="noreferrer"
            >
              국립중앙도서관 대한민국 신문아카이브 · 공공누리 제1유형
            </a>
          </div>
        ) : modal === "image" ? (
          <div className="full">
            <img
              key={row.id}
              src={asset("/" + row.image)}
              alt="장입가격 원문 확대"
            />
            <small>이미지 출처: 국립중앙도서관</small>
          </div>
        ) : null}
      </dialog>
    </>
  );
}
const root = createRoot(document.getElementById("root")!);
root.render(<p className="loading">시세 자료를 불러오는 중입니다.</p>);
load()
  .then((data) => root.render(<App data={data} />))
  .catch((err) =>
    root.render(
      <div className="loading">
        {String(err)}{" "}
        <button onClick={() => location.reload()}>다시 시도</button>
      </div>,
    ),
  );
