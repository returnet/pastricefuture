import { SourceCredit } from "./SourceCredit";
import { PlateImage } from "./PlateImage";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  ArrowRight,
  ChartLine,
  Expand,
  ExternalLink,
  Search,
  X,
} from "lucide-react";
import { original, pretty, price, type Dataset, type Quote } from "./data";
import { magazine, museum, stories, type Story } from "./stories";
import "./reader.css";

const words = [
  [
    "미두",
    "米豆",
    "쌀과 콩을 가리킨다. 인천 시장에서 장래에 인도할 곡물의 값을 정해 거래하던 일을 이렇게도 불렀다.",
  ],
  [
    "기미",
    "期米",
    "기한을 정해 거래하는 쌀. 신문의 ‘인천기미’는 인천 시장의 쌀 선물 시황을 찾는 단서다.",
  ],
  [
    "취인소",
    "取引所",
    "매수와 매도 주문을 모아 거래를 성립시키던 곳. 오늘날의 거래소에 해당한다.",
  ],
  [
    "월물",
    "月物",
    "인도하거나 결제할 달로 구분하는 계약. 같은 날에도 월물에 따라 가격이 다르다.",
  ],
  [
    "당한",
    "當限",
    "신문에 나오는 세 월물 중 결제 시점이 가장 가까운 계약이다.",
  ],
  [
    "중한",
    "中限",
    "당한과 선한 사이의 월물. 다른 월물에서 거래가 이뤄져도 이 열은 빌 수 있다.",
  ],
  [
    "선한",
    "先限",
    "세 월물 가운데 결제 시점이 가장 먼 계약. 시간이 지나면 이 자리를 차지하는 계약도 바뀐다.",
  ],
  [
    "전장과 후장",
    "前場 · 後場",
    "하루의 앞 장과 뒤 장. 전장만 실린 표를 읽을 때는 그날 나머지 시간의 가격을 알 수 없다.",
  ],
  [
    "절",
    "節",
    "한 장을 나눈 거래 차례. 제1절부터 몇 절까지 있는지는 시기와 표에 따라 다르다.",
  ],
  [
    "시가와 종가",
    "初付 · 止價",
    "표에 적힌 시작 가격과 마감 가격이다. 고가(高價)와 저가(低價)는 해당 구간에서 가장 높고 낮은 값이다.",
  ],
  [
    "거래 불성립",
    "不出來",
    "해당 절에서 매매가 성립하지 않은 상태. 0원 체결로 계산하면 안 된다.",
  ],
  [
    "장입가격",
    "帳入價格",
    "장부에 정산 기준으로 적는 가격. 이 차트는 신문의 장입가격 열과 장중 절별 가격을 따로 보관한다.",
  ],
  [
    "원과 전",
    "圓 · 錢",
    "당시 1원은 100전이다. 四十七圓十五錢은 47원 15전, 차트에는 47.15로 표시된다.",
  ],
  ["석", "石", "곡식의 부피를 세는 단위. 시세표에서 거래량을 읽을 때 쓰인다."],
  [
    "발회와 납회",
    "發會 · 納會",
    "일정 기간의 첫 거래와 마지막 거래. 당한납회는 가장 가까운 월물의 마지막 장이고, 대납회는 한 해의 마지막 장이다.",
  ],
  [
    "신보",
    "新甫",
    "새로 거래를 시작한 월물 또는 그 첫 시세. 신문 이름에 쓰이는 신보(新報)와 한자가 다르다.",
  ],
  [
    "수도·인수도",
    "受渡",
    "계약에 따라 매도자가 물품을 넘기고 매수자가 대금을 내고 인수하는 절차. 쌀을 받을 권리를 나타내는 미권을 넘기기도 했다.",
  ],
  [
    "반대매매",
    "轉賣 · 買戾",
    "같은 월물에서 매수한 만큼 팔거나 매도한 만큼 되사서 계약을 정리하고 가격 차이를 정산하는 방법.",
  ],
  [
    "월물 교체",
    "롤오버",
    "기존 월물을 정리하고 더 먼 월물에 같은 방향의 계약을 새로 여는 것. 시세표의 선한 열만 계속 읽는 것과 구분한다.",
  ],
  ["중매점", "仲買店", "매매 주문을 받아 장내에서 거래를 중개하던 곳이다."],
  [
    "증거금",
    "證據金",
    "계약 이행을 보증하기 위해 맡기는 금액. 계약에 적힌 곡물 전체의 값과 구분한다.",
  ],
];

function Glossary() {
  const [term, search] = useState("");
  const filtered = words.filter((row) =>
    row.join(" ").normalize("NFKC").includes(term.trim().normalize("NFKC")),
  );
  return (
    <section className="wordbook">
      <div className="wordtop">
        <h2>미두 용어 사전</h2>
        <label>
          <Search />
          <input
            type="search"
            aria-label="용어 검색"
            placeholder="한글 또는 한자로 찾기"
            value={term}
            onChange={(e) => search(e.target.value)}
          />
        </label>
      </div>
      <dl>
        {filtered.map(([ko, han, meaning]) => (
          <div key={ko}>
            <dt>
              {ko} <span>{han}</span>
            </dt>
            <dd>{meaning}</dd>
          </div>
        ))}
      </dl>
      {!filtered.length && (
        <p>
          일치하는 용어가 없습니다.{" "}
          <button onClick={() => search("")}>전체 보기</button>
        </p>
      )}
      <div className="references">
        <a href={magazine} target="_blank" rel="noreferrer">
          별건곤 1928년 8월호 · 미두취인소의 비밀내막 <ExternalLink />
        </a>
        <a href={museum} target="_blank" rel="noreferrer">
          인천광역시립박물관 · 미두취인소 계산서 <ExternalLink />
        </a>
      </div>
    </section>
  );
}

function Receipt() {
  const [lots, quantity] = useState(1000),
    [cents, difference] = useState(1);
  return (
    <div className="receipt">
      <h3>거래량에 따른 금액 차이</h3>
      <label>
        수량 <b>{lots.toLocaleString("ko-KR")}석</b>
        <input
          type="range"
          aria-label="수량(석)"
          min={100}
          max={2000}
          step={100}
          value={lots}
          onChange={(e) => quantity(+e.target.value)}
        />
      </label>
      <label>
        한 석당 차이 <b>{cents}전</b>
        <input
          type="range"
          aria-label="한 석당 가격 차이(전)"
          min={1}
          max={100}
          value={cents}
          onChange={(e) => difference(+e.target.value)}
        />
      </label>
      <output aria-live="polite">
        {lots.toLocaleString("ko-KR")}석 × {cents}전{" "}
        <strong>{((lots * cents) / 100).toLocaleString("ko-KR")}원</strong>
      </output>
      <small>가상 계산 · 당시 원 단위, 100전 = 1원</small>
    </div>
  );
}

function Sections({ q }: { q: Quote }) {
  const [contract, choose] = useState(2);
  const values = q.sessions![contract];
  if (values.some((x) => x === null)) return null;
  const prices = values as number[],
    lo = Math.min(...prices),
    hi = Math.max(...prices);
  return (
    <section className="readbox">
      <div className="session-head">
        <h3>제1절부터 제10절까지</h3>
        <div>
          {["중한", "선한"].map((name, k) => (
            <button
              key={name}
              aria-pressed={contract === k + 1}
              onClick={() => choose(k + 1)}
            >
              {name}
            </button>
          ))}
        </div>
      </div>
      <div className="step-prices">
        {prices.map((v, j) => (
          <div
            key={j}
            style={{
              paddingTop: (1 - (v - lo) / Math.max(hi - lo, 1)) * 48 + 4,
            }}
          >
            <b>{price(v)}</b>
            <i
              style={{ background: contract === 2 ? "var(--red)" : "#3164ad" }}
            />
            <small>{j + 1}절</small>
          </div>
        ))}
      </div>
      <p>
        첫 절 {price(prices[0])}원 · 마지막 절 {price(prices.at(-1)!)}원 · 고저
        차이 {(hi - lo) / 10}전
      </p>
      <small>
        세로 위치는 선택한 월물의 최저가와 최고가를 기준으로 합니다.
      </small>
    </section>
  );
}

const milestones = [
  ["발회", "30.70"],
  ["4월 고가", "33.50"],
  ["8월 도달가", "34.00"],
  ["12월 최고가", "35.10"],
  ["납회", "34.90"],
];
function Yearbook() {
  return (
    <section className="readbox">
      <h3>연보 속 인천기미 · 3등 합격미</h3>
      <dl className="milestones">
        {milestones.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>
              {value}
              <small> 원</small>
            </dd>
          </div>
        ))}
      </dl>
      <small>
        1924년도 시정연보에 등장하는 다섯 시점. 월평균과 구분해 읽으세요.
      </small>
    </section>
  );
}

function Detail({
  story,
  data,
  chart,
}: {
  story: Story;
  data: Dataset;
  chart: (q: Quote) => void;
}) {
  const q = (data.quotes.find((v) => v.id === story.chart) ??
    data.first.find((v) => v.id === story.chart))!;
  const clip = story.clipping ?? q.id;
  const ref = data.news.find((r) => r[0] === clip)!;
  const [paper, change] = useState(1);
  const closingPapers = [
    [
      "회사령 공포",
      "CNTS-00094981202",
      "매일신보가 인천 미두시장의 폐지와 조선미곡시장주식회사 설립 계획을 전했다.",
    ],
    ["폐장 보도", clip, story.caption],
    [
      "해산식 보도",
      "CNTS-00094993562",
      "해산식은 영업 종료 3주 뒤인 11월 28일 열렸다.",
    ],
  ];
  const [, imageId, caption] = closingPapers[paper];
  const imageRef = data.news.find((r) => r[0] === imageId)!;
  const image = story.clipping ? "clippings/" + imageId + ".webp" : q.image;
  const dialog = useRef<HTMLDialogElement>(null);
  const scroll = useRef<HTMLDivElement>(null);
  const [actual, enlarge] = useState(false);
  function align() {
    if (scroll.current) {
      scroll.current.scrollLeft = scroll.current.scrollWidth;
      scroll.current.scrollTop = 0;
    }
  }
  useLayoutEffect(align, [actual]);
  const events = data.events.filter((e) => story.related?.includes(e.id));
  return (
    <article className="story">
      <div className="story-heading">
        <div className="read-label">
          {story.section} <span>·</span> {pretty(ref[1])}
        </div>
        <h2>{story.title}</h2>
      </div>
      <div className="spread">
        <div className="read-copy">
          {story.paragraphs.map((t) => (
            <p key={t}>{t}</p>
          ))}
          <button className="chart-jump" onClick={() => chart(q)}>
            <ChartLine />
            {story.chartLabel}
            <ArrowRight />
          </button>
        </div>
        <figure className="press">
          {story.slug === "closing" && (
            <div className="paperswitch">
              {closingPapers.map(([label], i) => (
                <button
                  key={label}
                  aria-pressed={paper === i}
                  onClick={() => change(i)}
                >
                  {label}
                </button>
              ))}
            </div>
          )}
          <button
            className="facsimile"
            aria-label="신문 지면 확대"
            onClick={() => {
              dialog.current?.showModal();
              align();
            }}
          >
            <PlateImage key={imageId} path={image} alt={imageRef[4]} />
            <Expand />
          </button>
          <figcaption>
            {caption}
            <a href={original(imageId)} target="_blank" rel="noreferrer">
              {imageRef[2]} {pretty(imageRef[1])} · {imageRef[3]}{" "}
              <ExternalLink />
            </a>
            <SourceCredit kind="image" />
          </figcaption>
        </figure>
      </div>
      {story.slug === "sessions" && <Sections q={q} />}
      {story.slug === "yearbook" && <Yearbook />}
      {story.slug === "receipt" && <Receipt />}
      {story.slug === "dates" && (
        <div className="readbox">
          <h3>기사에 적힌 12월 18일 전장</h3>
          <div className="read-dates">
            {data.notes
              .filter((n) => n.id === q.id)
              .map((n) => (
                <div key={n.contract + n.section}>
                  <span>
                    {n.contract} · {n.section}
                  </span>
                  <b>{n.raw}</b>
                  <span>
                    {n.ticks === null ? "거래 불성립" : price(n.ticks) + "원"}
                  </span>
                </div>
              ))}
          </div>
        </div>
      )}
      {events.length > 1 && (
        <section className="read-news">
          <h3>발행일로 따라가는 기사</h3>
          {events.map((e) => (
            <a key={e.id} href={e.url} target="_blank" rel="noreferrer">
              <time>{pretty(e.date)}</time>
              <span>{e.title}</span>
              <ExternalLink />
            </a>
          ))}
        </section>
      )}
      <div className="references">
        {story.links?.map(([name, href]) => (
          <a key={href} href={href} target="_blank" rel="noreferrer">
            {name}
            <ExternalLink />
          </a>
        ))}
        {q.other && (
          <a href={original(q.other)} target="_blank" rel="noreferrer">
            대조 지면 · 경성일보
            <ExternalLink />
          </a>
        )}
        <small>가격은 독립 검수 전의 초벌 판독값입니다.</small>
      </div>
      <dialog
        ref={dialog}
        aria-label="지면 원문"
        onClose={() => enlarge(false)}
        className="read-zoom"
        onClick={(e) => {
          if (e.target === dialog.current) dialog.current.close();
        }}
      >
        <div className="modalhead">
          <strong>
            {imageRef[2]} · {pretty(imageRef[1])} · {imageRef[3]}
          </strong>
          <button
            className="paper-size"
            aria-pressed={actual}
            onClick={() => enlarge(!actual)}
          >
            {actual ? "화면 맞춤" : "원본 크기"}
          </button>
          <button aria-label="닫기" onClick={() => dialog.current?.close()}>
            <X />
          </button>
        </div>
        <div
          className={"paper-scroll" + (actual ? " actual" : "")}
          ref={scroll}
        >
          <PlateImage onLoad={align} path={image} alt={imageRef[4]} />
        </div>
        <SourceCredit kind="image" />
      </dialog>
    </article>
  );
}

export function Reader({
  slug,
  choose,
  chart,
  data,
}: {
  slug: string;
  choose: (s: string) => void;
  chart: (q: Quote) => void;
  data: Dataset;
}) {
  const idx = stories.findIndex((s) => s.slug === slug);
  const items = useMemo(
    () => [
      ...stories,
      { slug: "words", short: "미두 용어 사전", year: "부록" },
    ],
    [],
  );
  const selected = idx < 0 ? items.length - 1 : idx;
  return (
    <main className="reader">
      <section className="read-index" aria-label="목차">
        <h1>미두 읽기</h1>
        <div className="read-menu">
          {items.map((s, i) => (
            <button
              key={s.slug}
              aria-current={selected === i ? "page" : undefined}
              onClick={() => choose(s.slug)}
            >
              <span>{s.year}</span>
              {s.short}
            </button>
          ))}
        </div>
        <select
          aria-label="읽을거리 선택"
          value={slug}
          onChange={(e) => choose(e.target.value)}
        >
          {items.map((s) => (
            <option key={s.slug} value={s.slug}>
              {s.year} · {s.short}
            </option>
          ))}
        </select>
      </section>
      <div className="article-page">
        {idx >= 0 ? (
          <Detail key={slug} story={stories[idx]} data={data} chart={chart} />
        ) : (
          <Glossary />
        )}
        <button
          className="read-next"
          onClick={() => choose(items[(selected + 1) % items.length].slug)}
        >
          {selected === items.length - 1 ? "처음으로" : "다음"}{" "}
          <b>{items[(selected + 1) % items.length].short}</b>
          <ArrowRight />
        </button>
      </div>
    </main>
  );
}
