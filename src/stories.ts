export type Story = {
  slug: string;
  year: string;
  section: string;
  short: string;
  title: string;
  paragraphs: string[];
  // Each image is either a reviewed news clipping or the chart's own evidence.
  clipping?: string;
  caption: string;
  chart: string;
  chartLabel: string;
  related?: string[];
  links?: [string, string][];
};

export const magazine =
  "https://db.history.go.kr/contemp/level.do?levelId=ma_015_0140_0180";
export const museum = "https://www.incheon.go.kr/museum/MU010308/3029245";
export const yearbook = "https://db.history.go.kr/id/su_007_1924_99_99_1670";

export const stories: Story[] = [
  {
    slug: "reopening",
    year: "1919",
    section: "거래소의 위기",
    short: "인천미두취인소 휴회와 재개",
    title: "1919년 3월 휴회와 6월 2일 거래 재개",
    paragraphs: [
      "『매일신보』 3월 22일자는 인천미두취인소가 20일 전장과 후장을 모두 쉬었다고 전했다. 같은 신문은 30일 백만 원 규모의 결손을 보도하고 31일 ‘대파탄’이라는 제목의 사설을 실었다.",
      "6월 3일자에 따르면 2일 전장에 당한과 중한은 거래가 성립하지 않았다. 선한은 시가 38원 80전, 고가 39원 50전, 종가 38원 12전이었다.",
    ],
    clipping: "CNTS-00094068520",
    caption: "인천미두취인소의 결손을 보도한 매일신보 기사.",
    chart: "CNTS-00094073367",
    chartLabel: "휴회 전후와 재개일 캔들",
    related: [
      "CNTS-00094068004",
      "CNTS-00094068567",
      "CNTS-00094068853",
      "CNTS-00094072196",
      "CNTS-00094073367",
    ],
  },
  {
    slug: "dates",
    year: "1919",
    section: "시세표 읽기",
    short: "12월 18일 시황과 19일 시세표",
    title: "『매일신보』 1919년 12월 20일자 인천기미",
    paragraphs: [
      "12월 20일자 2면의 인천기미 시황은 18일 전장을, 시세표는 19일 거래를 기록했다.",
      "18일 제1절의 당한과 중한에는 ‘不出來’(거래 불성립)라고 적혀 있다. 중한은 제5절에 47원 15전으로 첫 거래가 성립했다.",
    ],
    clipping: "CNTS-00094086481",
    caption: "인천기미 12월 18일 전장 시황.",
    chart: "CNTS-00094086481",
    chartLabel: "12월 19일 표와 18일 시황",
  },
  {
    slug: "telegram",
    year: "1920",
    section: "정보와 시장",
    short: "오사카 시세 허위 전보",
    title: "인천취인소 허위 전보 사건",
    paragraphs: [
      "『매일신보』 1920년 2월 23일자는 인천취인소에 오사카 시세를 전한 전보가 허위였으며 중매인도 그 내용을 믿었다고 보도했다.",
      "같은 신문 24일자에 23일 전장 시세가 실렸다.",
    ],
    clipping: "CNTS-00094090551",
    caption: "표제의 僞電은 허위 전보, 大阪은 오사카다.",
    chart: "CNTS-00094090599",
    chartLabel: "2월 23일 전장 시세",
    related: ["CNTS-00094090551"],
  },
  {
    slug: "gate",
    year: "1920",
    section: "시장과 일상",
    short: "예방주사 증명과 시장 출입",
    title: "인천 미두시장 출입 제한",
    paragraphs: [
      "『매일신보』는 인천 중매점을 드나드는 사람 가운데 경성을 오가는 이가 많았고, 경찰이 호열자(콜레라) 예방주사 증명이 없는 사람의 시장 출입을 금지했다고 보도했다.",
    ],
    clipping: "CNTS-00094104446",
    caption: "『매일신보』 1920년 8월 15일자 3면.",
    chart: "CNTS-00094104338",
    chartLabel: "8월 13일 시세와 15일 기사",
    links: [
      [
        "한국민족문화대백과사전 · 콜레라",
        "https://encykorea.aks.ac.kr/Article/E0058644",
      ],
    ],
    related: ["CNTS-00094104446"],
  },
  {
    slug: "yearbook",
    year: "1924",
    section: "기록 대조",
    short: "1924년 3등 합격미 가격",
    title: "인천기미 발회가와 납회가",
    paragraphs: [
      "조선총독부 『시정연보』의 1924년 인천기미 3등 합격미 발회가는 30원 70전이다. 『조선신문』 1월 8일자 선한 제1절 시가도 30원 70전이다.",
      "연보에 기록된 12월 최고가는 35원 10전, 납회가는 34원 90전이다.",
    ],
    caption: "『조선신문』 1월 8일자 인천기미 시세표.",
    chart: "CNTS-00076840568",
    chartLabel: "1월 8일자 선한 첫 시가",
    links: [["조선총독부 시정연보 · 1924년도 물가", yearbook]],
  },
  {
    slug: "sessions",
    year: "1925",
    section: "시세표 읽기",
    short: "전장 10절 가격",
    title: "1925년 9월 14일 인천기미 전장",
    paragraphs: [
      "『조선신문』 9월 15일자 선한은 제1절 33원 64전, 제3절 33원 59전, 제10절 33원 69전이다.",
      "같은 거래일의 『경성일보』와 중한·선한 두 행을 대조했다.",
    ],
    caption: "『조선신문』 9월 15일자 시세표. 표제의 거래일은 14일이다.",
    chart: "CNTS-00088346616",
    chartLabel: "9월 15일자 절별 가격표",
  },
  {
    slug: "receipt",
    year: "1937",
    section: "거래의 단위",
    short: "옥취인점 계산서",
    title: "1937년 3월 13일 옥취인점 계산서",
    paragraphs: [
      "인천광역시립박물관의 옥취인점 계산서 해설에 따르면 쌀 1,000석의 4개월 기한 가격은 30엔, 5개월 기한 가격은 31엔이었다.",
      "같은 날 발행된 『경성일보』에는 3월 12일 전장의 선한 제1절 가격이 실렸다.",
    ],
    caption: "『경성일보』 3월 13일자 인천 시세표.",
    chart: "CNTS-00129034430",
    chartLabel: "경성일보 3월 12일 선한",
    links: [["인천광역시립박물관 · 미두취인소 계산서", museum]],
  },
  {
    slug: "closing",
    year: "1939",
    section: "시장의 끝",
    short: "미두시장 폐장과 미곡시장 전환",
    title: "인천 미두시장 폐장과 조선미곡시장주식회사",
    paragraphs: [
      "1939년 9월 22일 『매일신보』는 조선미곡시장주식회사령 공포를 보도했다. 기존 미곡 거래소를 폐지하고 새 회사가 미곡 매매를 맡는다는 내용이다.",
      "『경성일보』 10월 3일자에 실린 2일 전장의 선한 제1절은 35원 90전이다. 수록된 마지막 시세다.",
      "『매일신보』 11월 8일자는 인천 미두시장이 7일 오후 장을 끝으로 문을 닫았다고 전했다. 같은 신문 29일자는 28일 열린 해산식을 보도했다.",
      "1940년 1월 13일자 『매일신보』는 인천 미곡시장의 2월 1일 개업을 예고했다.",
    ],
    clipping: "CNTS-00094989140",
    caption: "『매일신보』 11월 8일자 폐장 보도.",
    chart: "CNTS-00129892483",
    chartLabel: "마지막으로 판독한 10월 2일 가격",
    related: [
      "CNTS-00094981202",
      "CNTS-00094989140",
      "CNTS-00094993562",
      "CNTS-00095000737",
    ],
    links: [
      [
        "조선신문 1939.10.25 · 인천 미두부의 신규 매매 중단 결정 보도",
        "https://www.nl.go.kr/newspaper/detail.do?content_id=CNTS-00124929741",
      ],
    ],
  },
];
export function storyFor(id: string) {
  return stories.find(
    (s) => s.chart === id || s.clipping === id || s.related?.includes(id),
  );
}
