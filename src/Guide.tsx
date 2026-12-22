import { SourceCredit } from "./SourceCredit";
import { PlateImage } from "./PlateImage";
import { useState, type ReactNode } from "react";
import { ChartLine, ExternalLink } from "lucide-react";
import { asset, original, price, type Quote } from "./data";
import { magazine } from "./stories";
import "./guide.css";

const book = (page: number) =>
  "https://www.isi.or.kr/data/b_data/인천학자료총서제13호원고.pdf#page=" + page;
const pages = ["차트 읽기", "만기와 실물 인수", "현대 선물과 비교"] as const;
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
        <strong>시세표 예시</strong>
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
          ? "10월물은 선한에서 중한을 거쳐 당한이 됩니다. 표에서 자리가 바뀌어도 계약의 결제월은 10월 그대로입니다."
          : "선한만 따라가면 10월물에서 11월물, 12월물로 바뀝니다. 월 경계의 가격 차이에는 서로 다른 계약의 가격 차이도 섞입니다."}
      </p>
    </div>
  );
}

function Contracts({ example, visit, cutoff }: Example) {
  return (
    <>
      <h3>만기의 기준이 무엇이었을까?</h3>
      <p>
        만기는 <b>계약에 정해진 결제월</b>을 따랐습니다. 10월물은 8월에 사든
        9월에 사든 10월에 만기를 맞았습니다.
      </p>
      <p>
        인천미두취인소 초기 정관은 쌀 정기거래의 기한을 3개월로 정하고
        결제월별로 거래하도록 했습니다(제92조). 해당 월물의 거래는{" "}
        <b>약정 기일 전날 본장</b>에서 마쳤습니다(제83조).
      </p>
      <p>
        가장 가까운 월물의 마지막 장을 <b>당한납회(當限納會)</b>, 새로 거래를
        시작한 월물이나 그 첫 시세를 <b>신보(新甫)</b>라고 불렀습니다.
      </p>
      <p className="guide-note">
        차트의 ‘만기’ 표식은 당한의 마지막 거래일, ‘전환’은 새 월물의 거래
        개시일입니다. 점선 테두리의 ‘예상’은 개장 기록과 확인된 날짜의 간격으로
        계산한 날짜입니다. ‘만기·전환’에서 예상일을 끄면 지면에서 확인한 기록만
        남습니다. 휴회·파탄 위험 구간은 계산에서 제외합니다.
      </p>
      <MonthExample />
      <p>
        예를 들어 10월물 매수를 11월물로 옮기려면 10월물을 팔아 정리하고
        11월물을 새로 사야 합니다. 오늘날의 <b>롤오버</b>입니다. 1931년
        『인취성쇠기』에도 매도자가 계약을 갈아타거나 손절한 사례가 나옵니다.
      </p>
      <p className="guide-note">
        위 표는 월물 교체를 설명하는 예시입니다. 선한 열이 바뀐다고 내 계약이
        자동으로 연장되는 것은 아닙니다. 차트는 월물이 바뀔 때의 가격 차이를
        보정하지 않습니다.
      </p>
      {cutoff >= "1924-09-02" && (
        <details>
          <summary>1924년 9월, 새로 등장한 11월물</summary>
          <p>
            『매일신보』 9월 2일자 인천기미 시황에는 ‘新甫十一月限’이 보입니다.
            9월 장에 새로 나온 계약이 11월물이라는 뜻입니다.
          </p>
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
      <h3>쌀을 사기로 했다면 실제로 받았을까?</h3>
      <p>
        <b>만기 전에 정리할 때</b>는 같은 월물을 같은 수량만큼 반대로 거래해
        차액을 정산할 수 있었습니다. 매수자는 되팔고, 매도자는 되삽니다.
      </p>
      <p>
        <b>실물로 결제할 때</b>는 수도(受渡), 곧 인수도 절차를 밟았습니다. 초기
        정관 제100조에 따르면 매도자는 인도할 쌀의 종류와 보관 장소를 신고하고
        매수자는 증거금 등을 뺀 잔금을 냈습니다. 취인소는 양쪽이 입회한 가운데
        현품을 검사해 넘긴 뒤 매도자에게 대금을 지급했습니다.
      </p>
      <p>
        <b>마지막 거래일과 인도일은 구별됩니다.</b> 『인취성쇠기』는 결제월
        말일에 대금을 내고 다음 달 1일부터 쌀을 넘기던 옛 방식과 1931년 당시의
        미권(米券) 인수도를 구분합니다. 미권은 쌀을 인수할 권리를 나타내는
        증서입니다.
      </p>
      {cutoff >= "1928-11-30" && (
        <section className="delivery-case">
          <h4>1928년 11월 29일 · 인천의 당한납회</h4>
          <p>
            『조선신문』은 11월 30일자에 전날 오전장으로 당한 거래를 마쳤다고
            보도했습니다. 인수도 물량은 <b>1,900석</b>, 가격은 <b>24원 80전</b>
            이었습니다. 이 물량은 하루 전체 거래량과 구별됩니다.
          </p>
          {example && (
            <p>
              같은 날 『경성일보』 시세표의 <b>선한 제1절</b>은 차트에서{" "}
              <b>{price(example.ticks[2])}원</b>으로 판독했습니다. 월물과 가격을
              정한 시점이 달라 두 가격을 빼서 하루 손익을 계산할 수 없습니다.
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
        따르도록 했습니다. 시기별 규정이 달라 차트 전체에 같은 만기일을 적용하지
        않았습니다.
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
        <small>
          정관과 연재 기사는 김명수 편역 『인취성쇠기』(인천학연구원, 2015)에
          수록된 자료입니다.
        </small>
      </div>
    </>
  );
}

function Comparison() {
  return (
    <>
      <h3>인천 미두와 오늘날의 선물</h3>
      <p>
        두 시장 모두 미래에 주고받을 상품의 가격을 미리 정하고, 증거금을 맡기며,
        만기 전에 반대매매로 거래를 끝낼 수 있습니다. 가격 변동에 대비할 수도
        있고 시세 차익을 노릴 수도 있습니다.
      </p>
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
            <td>
              초기 정관은 쌀·콩 한 계약을 50석으로 정하고 1석당 값을 불렀습니다.
            </td>
            <td>
              시카고상품거래소(CBOT)의 벼 선물은 장립종 벼 20만 파운드가 한
              계약의 기준입니다.
            </td>
          </tr>
          <tr>
            <th scope="row">월물과 만기</th>
            <td>
              초기 정관은 3개월 기한을 정하고 결제월별로 거래하도록 했습니다.
            </td>
            <td>
              CBOT 벼 선물은 홀수 달이 결제월입니다. 그달 15일 직전 영업일에
              거래가 끝납니다.
            </td>
          </tr>
          <tr>
            <th scope="row">주문과 증거금</th>
            <td>
              중매점을 통해 장내에서 거래했습니다. 처음 내는 증거금과 시세
              변동에 따른 추가 증거금이 있었습니다.
            </td>
            <td>
              CME 청산소가 매도자와 매수자 사이에서 양쪽의 거래 상대가 됩니다.
              정산에 따라 증거금이 부족하면 추가 납입이 필요할 수 있습니다.
            </td>
          </tr>
          <tr>
            <th scope="row">최종 결제</th>
            <td>
              쌀의 품질을 검사하고 실물을 넘겼으며, 미권을 주고받은 기록도
              있습니다.
            </td>
            <td>
              CBOT 벼 선물은 지정 창고가 발행한 출하증서로 인도합니다.
              한국거래소 코스피200 선물은 현금으로 결제합니다.
            </td>
          </tr>
        </tbody>
      </table>
      <h3>차액만 주고받으면 모두 현금결제일까?</h3>
      <p>
        쌀을 인수할 수 있는 계약도 <b>만기 전에 반대매매</b>하면 차액만
        남습니다. 반면 코스피200 선물은 만기까지 보유해도 지수 자체를 주고받지
        않고 <b>최종 결제금액을 현금</b>으로 정산합니다.
      </p>
      <p className="guide-note">
        인천의 수치는 1899년 6월을 영업 기산일로 적은 초기 정관의 예입니다. 차트
        전 기간에 50석을 일괄 적용해 거래 건수나 손익을 계산할 수 없습니다.
      </p>
      <div className="guide-refs">
        <strong>비교 근거</strong>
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

function ChartGuide() {
  return (
    <>
      <h3>무엇을 보여주나요?</h3>
      <p>
        신문에서 복원한 쌀 선물 가격입니다. 신문별 차트에서 매일신보는 표의
        거래일, 조선신문은 발행일을 가로축에 씁니다. 조선신문의 朝取期米는 표의
        원래 시장명으로 표시하며 계약의 연속성을 가정하지 않습니다. 당시
        1원(圓)은 100전(錢)입니다. 당한·중한·선한은 원문 순서대로 가까운
        월물부터 표시합니다. 각 날짜의 실제 결제월은 아직 대조 중입니다.
        D·W·M·Y는 차트의 집계 주기이고, 만기는 개별 계약이 끝나는 시점입니다.
      </p>
      <p>
        라인과 점은 각 기간에 마지막으로 확인한 전장 가격입니다. 캔들의 마지막
        값도 같습니다. 시가만 전하는 기사나 일부 절만 남은 표에서는 마지막
        관측가가 종가와 다를 수 있습니다. 매일신보는 평균가격·공정가격 또는 전장
        시세, 조선신문과 경성일보는 선한 가격을 씁니다. 일봉은 원문에 기재된
        시·고·저·종을 우선합니다. 절별 표는 전체 절의 절반 이상이면서 최소 세
        절을 읽으면 캔들로 표시합니다. 5·6절 표는 3개, 7절 표는 4개, 10절 표는
        5개가 기준입니다. 미달하면 마지막 관측가를 점으로 표시합니다.
      </p>
      <p>
        일부 절만 판독한 캔들은 상승일에 연한 빨강, 하락일에 연한 파랑으로
        표시합니다. 확인한 첫 가격과 마지막 가격으로 몸통을, 확인한 최고·최저
        가격으로 꼬리를 그립니다. 실제 시가·종가와 다를 수 있고, 빠진 절의
        고점·저점은 알 수 없습니다. 주·월·연봉도 일부 판독분을 포함하면 연한
        색으로 표시합니다.
      </p>
      <p>
        점선은 가격 기준이 바뀌거나 여러 기준이 섞인 기간을 잇습니다. 점선 위에
        가격을 만들어 넣지 않습니다. 관측값이 없는 주·월·연도와 거래소 휴회
        구간은 선을 끊습니다. ‘월물 비교’를 켜면 매일신보의 장입가격과
        조선신문에서 월물별로 마지막에 읽힌 가격을 볼 수 있습니다.
      </p>
      <p>
        ‘통합’은 매일신보와 경성일보의 거래일, 조선신문의 표제에서 확인한
        거래일을 사용합니다. 경성일보 수록 전의 날짜 미상 시세는 발행일로
        표시합니다. 수록 기간이 겹치면 발행일이 같은 두 신문의 인천 선한 전장을
        절별로 대조합니다. 날짜나 가격의 근거가 부족하면 경성일보만 사용합니다.
        조선신문만 있고 거래일을 확인할 수 없는 기록은 ‘매일신보 · 조선신문’에서
        볼 수 있습니다.
      </p>
      <p>
        같은 절의 가격이 다르면 해당 절을 비워 두고, 제1절만 일치한 연결은
        잠정으로 표시합니다. 사료 대조에서 신문명을 누르면 지면을 바꿀 수
        있습니다. 거래량은 한 번만 집계하며 재판독 후에도 수량이 다르면 합계에서
        제외합니다.
      </p>
      <p>
        거래량 막대는 인천 미두 표 전체의 거래량(出來高)을 석 단위로 표시합니다.
        누계와 미결제약정은 제외했습니다. 거래량을 확인하지 못한 날은 비워
        둡니다. 주·월·연봉에는 확인한 수량의 합과 시세 관측일 중 거래량을 읽은
        일수를 표시합니다. 같은 거래가 여러 신문에 실릴 수 있으므로 두 계열을
        합산하지 마세요. 1922년 매일신보처럼 여러 호에 같은 수량이 반복되면
        지면에 적힌 값을 그대로 표시합니다. 전날 수치의 재게재일 수 있으며
        거래량도 독립 검수 전의 초벌 판독입니다.
      </p>
      <p>
        1919년 3월 20일부터 6월 1일까지는 휴회가 확인된 구간으로 회색
        표시합니다. 매일신보의 초기 평균가격 표는 원래 절 순서로 표시합니다.
        경성일보는 표제의 거래일에 선한 전장 가격을 표시합니다. 제1절만 확인한
        날에는 점을 찍습니다. 원 단위를 생략하고 전만 인쇄한 칸에는 같은 행에서
        앞서 명시한 원 단위를 적용하고 사료 대조란에 표시합니다. 1927~1931년
        매일신보·조선신문 차트의 청록색 점은 경성일보 거래일의 선한 제1절입니다.
        점을 누르면 경성일보 지면이 열립니다. 조선신문은 발행일 기준이므로 같은
        위치의 두 가격이 서로 다른 거래일을 가리킬 수 있습니다. 선한의 가장 먼
        결제월은 날짜에 따라 바뀝니다.
      </p>
      <h3>차트 주기</h3>
      <p>
        D는 관측일, W는 월요일부터 일요일까지의 주, M은 달력 월, Y는 연도
        단위입니다. 연말에 걸친 주는 목요일이 속한 해에서 찾을 수 있습니다.
        주·월·연봉의 시·고·저·종은 판독된 전장 가격 중 처음·최고·최저·마지막
        값입니다. 청록색 비교점은 해당 기간 마지막 관측일의 제1절이며 주 계열의
        집계와 CSV에서 제외합니다. 기준이 섞인 기간은 ‘복수 기준’으로
        표시합니다. ‘일별 근거’를 열면 개별 지면으로 돌아갈 수 있습니다.
      </p>
      <h3>어떻게 읽나요?</h3>
      <p>
        점을 클릭하거나 좌우 키로 날짜를 선택하세요. 선은 관측된 날짜만 이어
        주고, 누락된 월물 값은 연결하지 않습니다. 이동평균은 같은 기준의 연속된
        마지막 관측가 3개로 계산합니다. 월물 비교에서는 선한을 사용합니다.
        리플레이는 선택한 주기마다 한 칸씩 진행하며, 공개된 지면의 가장 늦은
        발행일까지 기사를 보여줍니다.
      </p>
      <h3>초벌 판독</h3>
      <p>
        자동 판독값은 독립 검수 전입니다. 원과 전 표기가 깨진 곳은 인접 시세와
        열을 대조해 단위만 복원하고 별표로 표시합니다. □는 미판독 또는 검토 중인
        값, ……는 원문 점선입니다. 같은 지면의 시황 기사와 표는 거래일이 다를 수
        있습니다. 기사 색인은 시세 관련 후보입니다.
      </p>
      <SourceCredit />
    </>
  );
}

export function Guide(props: Example) {
  const [page, select] = useState(0);
  return (
    <>
      <div className="guide-pages" role="group" aria-label="안내 항목">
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
          <ChartGuide />
        ) : page === 1 ? (
          <Contracts {...props} />
        ) : (
          <Comparison />
        )}
      </div>
    </>
  );
}
