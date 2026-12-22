import { SourceCredit } from "./SourceCredit";
import { PlateImage } from "./PlateImage";
import { useState, type ReactNode } from "react";
import { ChartLine, ExternalLink } from "lucide-react";
import { asset, original, price, type Quote } from "./data";
import { magazine } from "./stories";
import "./guide.css";

const book = (page: number) =>
  "https://www.isi.or.kr/data/b_data/인천학자료총서제13호원고.pdf#page=" + page;
const pages = ["시세 산출", "만기와 실물 인수", "현대 선물과 비교"] as const;
type Example = {
  example?: Quote;
  visit?: (date: string) => void;
  cutoff: string;
};
function Reference({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noreferrer">
      {children} <ExternalLink aria-hidden="true" />
    </a>
  );
}

function MonthExample() {
  const [follow, setFollow] = useState(true);
  return (
    <div className="month-example">
      <div className="month-options" role="group" aria-label="월물 이동 예시">
        <strong>결제월 예시</strong>
        <button aria-pressed={follow} onClick={() => setFollow(true)}>
          10월물 추적
        </button>
        <button aria-pressed={!follow} onClick={() => setFollow(false)}>
          선한 열 추적
        </button>
      </div>
      <table aria-label="세 달의 월물 교체 예시">
        <thead>
          <tr>
            <th scope="col">거래 시점</th>
            <th scope="col">당한</th>
            <th scope="col">중한</th>
            <th scope="col">선한</th>
          </tr>
        </thead>
        <tbody>
          {[8, 9, 10].map((month) => (
            <tr key={month}>
              <th scope="row">{month}월</th>
              {[0, 1, 2].map((offset) => (
                <td key={offset}>
                  {(follow ? month + offset === 10 : offset === 2) ? (
                    <mark>{month + offset}월물</mark>
                  ) : (
                    month + offset + "월물"
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p aria-live="polite">
        {follow
          ? "10월물의 위치 · 8월 선한 → 9월 중한 → 10월 당한"
          : "선한의 결제월 · 10월물 → 11월물 → 12월물"}
      </p>
    </div>
  );
}

function Contracts({ example, visit, cutoff }: Example) {
  return (
    <>
      <h3>결제월과 거래 기한</h3>
      <p>
        인천미두취인소 초기 정관 제92조는 쌀 정기거래의 기한을 3개월로 정했다.
        월물별 거래는 약정 기일 전날 본장에서 끝났다(제83조).
      </p>
      <p>
        당한납회(當限納會)는 결제월이 가장 가까운 월물의 마지막 장이다.
        신보(新甫)는 새로 거래를 시작한 월물이나 그 첫 시세를 뜻한다.
      </p>
      <MonthExample />
      {cutoff >= "1924-09-02" && (
        <details>
          <summary>1924년 9월 · 11월물 신보</summary>
          <p>『매일신보』 9월 2일자 인천기미 시황에 ‘新甫十一月限’이 실렸다.</p>
          <img
            loading="lazy"
            src={asset("/clippings/CNTS-00094225332.webp")}
            alt="매일신보 인천기미 기사 중 신보 십일월한이 적힌 대목"
          />
          <Reference href={original("CNTS-00094225332")}>
            매일신보 1924.09.02 · 2면 11단
          </Reference>
        </details>
      )}
      <h3>반대매매와 인수도</h3>
      <p>
        만기 전에는 같은 월물을 같은 수량만큼 반대로 거래해 차액을 정산했다.
        매수자는 되팔고 매도자는 되샀다.
      </p>
      <p>
        초기 정관 제100조는 실물 인수도 절차를 규정했다. 매도자는 쌀의 종류와
        보관 장소를 신고하고 매수자는 증거금 등을 뺀 잔금을 냈다. 취인소는
        양쪽이 입회한 자리에서 쌀을 검사해 인도한 뒤 매도자에게 대금을 지급했다.
      </p>
      <p>
        『인취성쇠기』는 결제월 말일에 대금을 내고 다음 달 1일부터 쌀을 넘기던
        방식과 1931년 당시 미권(米券)을 주고받던 방식을 기록했다. 미권은 쌀의
        인수 권리를 나타내는 증서다.
      </p>
      {cutoff >= "1928-11-30" && (
        <section className="delivery-case">
          <h4>1928년 11월 29일 · 인천의 당한납회</h4>
          <p>
            『조선신문』 11월 30일자는 전날 전장에 당한 거래가 끝났다고
            보도했다. 인수도 물량은 <b>1,900석</b>, 가격은 <b>24원 80전</b>
            이었다.
          </p>
          {example && (
            <p>
              같은 거래일 『경성일보』 시세표의 선한 제1절 가격은{" "}
              <b>{price(example.ticks[2])}원</b>이다.
            </p>
          )}
          <details>
            <summary>
              당한 인수도 기사{example ? "와 선한 가격표" : ""} 펼치기
            </summary>
            <figure>
              <img
                loading="lazy"
                src={asset("/clippings/CNTS-00099266257.webp")}
                alt="인천기미 당한수도고 기사에 적힌 1,900석과 24원 80전"
              />
              <figcaption>
                <Reference href={original("CNTS-00099266257")}>
                  조선신문 1928.11.30 · 4면 9단
                </Reference>
              </figcaption>
            </figure>
            {example && (
              <figure>
                <PlateImage
                  loading="lazy"
                  path={example.image}
                  alt="11월 29일 인천기미 전장 가격표의 선한 제1절"
                />
                <figcaption>
                  <Reference href={original(example.id)}>
                    경성일보 1928.11.30 · 4면 7단
                  </Reference>
                </figcaption>
              </figure>
            )}
            <SourceCredit kind="image" />
          </details>
          {example && visit && (
            <button className="guide-jump" onClick={() => visit(example.date)}>
              <ChartLine />
              11월 29일 선한 시세 보기
            </button>
          )}
        </section>
      )}
      <p className="guide-note">
        1931년 조선취인소령 제35조는 인수도와 결제, 그 연기를 거래소 업무규정에
        따르도록 했다.
      </p>
      <div className="guide-refs">
        <strong>당시 기록과 규정</strong>
        <Reference href={magazine}>
          별건곤 1928년 8월호 · 미두취인소의 비밀내막
        </Reference>
        <Reference href={book(425)}>
          인천미두취인소 초기 정관 · 제83조, 제92~96조, 제100조
        </Reference>
        <Reference href={book(88)}>
          인취성쇠기 제16·17회 · 갈아타기, 납회와 미권
        </Reference>
        <Reference href={book(174)}>
          인취성쇠기 제37회 · 1929년 인천의 인도미 검사
        </Reference>
        <Reference href={book(443)}>
          조선취인소령 제35·36조 · 결제와 연기
        </Reference>
        <small>김명수 편역, 『인취성쇠기』, 인천학연구원, 2015.</small>
      </div>
    </>
  );
}

function Comparison() {
  return (
    <>
      <h3>인천 미두와 현대 선물의 계약 조건</h3>
      <table
        className="contract-compare"
        aria-label="인천 미두와 현대 선물 비교"
      >
        <thead>
          <tr>
            <th scope="col">항목</th>
            <th scope="col">인천 미두</th>
            <th scope="col">현대 선물의 예</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">계약 단위</th>
            <td>초기 정관상 쌀·콩 50석. 호가는 1석당 가격.</td>
            <td>
              시카고상품거래소(CBOT) 벼 선물 1계약은 장립종 벼 20만 파운드.
            </td>
          </tr>
          <tr>
            <th scope="row">월물과 만기</th>
            <td>3개월 기한의 월물별 거래. 약정 기일 전날 본장에서 종료.</td>
            <td>
              CBOT 벼 선물은 홀수 달에 결제하며 해당 월 15일 직전 영업일에
              거래를 마친다.
            </td>
          </tr>
          <tr>
            <th scope="row">거래와 청산</th>
            <td>
              중매점이 주문을 중개했다. 최초 증거금과 추가 증거금이 있었다.
            </td>
            <td>CME 청산소가 매수자와 매도자 각각의 거래 상대방이 된다.</td>
          </tr>
          <tr>
            <th scope="row">최종 결제</th>
            <td>
              쌀의 품질 검사 후 현품 인도. 1931년 기록에는 미권 인수도 방식이
              나온다.
            </td>
            <td>
              CBOT 벼 선물은 지정 창고가 발행한 출하증서로 인도한다. 한국거래소
              코스피200 선물은 현금으로 결제한다.
            </td>
          </tr>
        </tbody>
      </table>
      <div className="guide-refs">
        <strong>규정과 문헌</strong>
        <Reference href={book(426)}>
          인천미두취인소 정관 · 제92~96조와 제100조
        </Reference>
        <Reference href={magazine}>별건곤 · 중매점과 증거금</Reference>
        <Reference href="https://www.cmegroup.com/rulebook/CBOT/II/17/17.pdf">
          CBOT 규정 제17장 · 벼 선물의 만기와 출하증서
        </Reference>
        <Reference href="https://www.cmegroup.com/education/courses/introduction-to-futures/understanding-futures-expiration-contract-roll">
          CME · 반대매매와 롤오버
        </Reference>
        <Reference href="https://www.cmegroup.com/education/courses/clearing/what-is-clearing">
          CME · 청산소의 역할
        </Reference>
        <Reference href="https://www.cmegroup.com/education/courses/introduction-to-futures/margin-know-what-is-needed">
          CME · 증거금과 추가 납입
        </Reference>
        <Reference href="https://www.krx.co.kr/contents/OPN/01/01040201/OPN01040201.jsp">
          한국거래소 · 코스피200 선물
        </Reference>
      </div>
    </>
  );
}

function Method() {
  return (
    <>
      <h3>인천 미두 전장 시세</h3>
      <p>
        단위는 쌀 1석당 원(圓)이며 1원은 100전(錢)이다. 당한·중한·선한은
        결제월이 가까운 순서다.
      </p>
      <h3>신문별 날짜와 가격</h3>
      <table aria-label="신문별 시세 기준">
        <thead>
          <tr>
            <th>신문</th>
            <th>날짜</th>
            <th>가격</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th>매일신보</th>
            <td>거래일</td>
            <td>평균가격·공정가격·전장 시세</td>
          </tr>
          <tr>
            <th>조선신문</th>
            <td>발행일</td>
            <td>선한 전장</td>
          </tr>
          <tr>
            <th>경성일보</th>
            <td>거래일</td>
            <td>선한 전장</td>
          </tr>
        </tbody>
      </table>
      <h3>통합 기준</h3>
      <p>
        발행일이 같은 조선신문과 경성일보의 인천 선한 전장 시세를 절별로
        대조했다. 거래일은 경성일보 표제를 따랐다. 조선신문 단독 자료는 표제의
        거래일을 쓰고 초기 자료 중 날짜가 없는 표는 발행일을 썼다.
      </p>
      <p>
        공통 가격이 제1절 하나인 경우는 잠정 연결로 분류했다. 두 표의 제1절이나
        거래일이 다르면 경성일보만 썼다. 그 밖의 절에 차이가 있을 때는 일치한
        절이 불일치한 절의 세 배 이상인 표를 연결하고, 불일치한 절은 제외했다.
      </p>
      <h3>집계</h3>
      <p>
        전장 시가·고가·저가·종가가 있는 표는 원문 값을 썼다. 절별 표에서는 절반
        이상이면서 최소 세 절을 판독한 날의 첫값·최고·최저·끝값으로 캔들을
        구성했다. 연한 캔들은 일부 가격이 빠진 구간이다. 1921년 9월 1일은 지면의
        고가가 저가보다 낮아 고가를 비우고 시가와 종가 중 큰 값을 관측 최고로
        표시했다.
      </p>
      <p>
        주봉은 월요일부터 일요일까지, 월봉과 연봉은 달력 기준이다. 이동평균은
        같은 가격 기준의 연속된 마지막 관측가 세 개를 쓴다. 월물 교체에 따른
        가격 차이는 보정하지 않았다.
      </p>
      <p>
        시세표의 거래량(出來高)은 석 단위로 하루 한 번 집계했다.
        누계·미결제약정과 재판독 후에도 수량이 다른 경우는 제외했다.
      </p>
      <SourceCredit />
    </>
  );
}

export function Guide(props: Example) {
  const [page, select] = useState(0);
  return (
    <>
      <div
        className="guide-pages"
        role="group"
        aria-label="거래 제도와 시세 산출"
      >
        {pages.map((item, i) => (
          <button
            key={item}
            aria-pressed={page === i}
            onClick={() => select(i)}
          >
            {item}
          </button>
        ))}
      </div>
      <div
        className="info"
        key={page}
        tabIndex={0}
        role="region"
        aria-label={pages[page]}
      >
        {page === 0 ? (
          <Method />
        ) : page === 1 ? (
          <Contracts {...props} />
        ) : (
          <Comparison />
        )}
      </div>
    </>
  );
}
