import { readFileSync, writeFileSync } from "node:fs";
import { read } from "./plates.mjs";

// Build descriptions and download links from the same snapshot as the chart.
export function discovery(html) {
  const canonical = html.match(/rel="canonical" href="([^"]+)"/)?.[1];
  if (!canonical || !canonical.endsWith("/"))
    throw Error("Missing canonical URL");
  const manifest = JSON.parse(read("data/manifest.json"));
  const part = (key) => JSON.parse(read("data/" + manifest.files[key].path));
  const prices = part("quotes").concat(part("first"));
  const days = prices.map((row) => row.date).sort();
  const title = "인천 미두 시세록";
  const description = html.match(/name="description" content="([^"]+)"/)?.[1];
  if (
    !description ||
    !html.includes(days[0].slice(0, 4)) ||
    !html.includes(days.at(-1).slice(0, 4))
  )
    throw Error("Review discovery text");
  const downloads = [
    ["merged", "통합 시세 · 기사 ID로 신문별 원자료와 연결"],
    ["quotes", "매일신보·조선신문의 인천 미두 시세"],
    ["first", "경성일보의 인천 선한 전장 제1절 및 열 절 판독 가격"],
  ].map(([key, name]) => ({
    "@type": "DataDownload",
    name,
    encodingFormat: "application/json",
    contentUrl: new URL("data/" + manifest.files[key].path, canonical).href,
    contentSize: manifest.files[key].bytes + " bytes",
  }));
  const creator = {
    "@type": "Organization",
    name: "Afirework",
    url: "https://www.afire.work/",
  };
  const source = "https://www.nl.go.kr/newspaper/dataset.do";
  const scans = "https://www.nl.go.kr/newspaper/introduce.do";
  const image = new URL("midu-chart.jpg", canonical).href;
  const jsonld = {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "WebPage",
        "@id": canonical,
        url: canonical,
        name: title,
        description,
        inLanguage: "ko",
        publisher: creator,
        mainEntity: { "@id": canonical + "#dataset" },
        image,
        isPartOf: { "@type": "WebSite", name: "Afirework", url: creator.url },
      },
      {
        "@type": "Dataset",
        "@id": canonical + "#dataset",
        name: "인천 미두 시세록 — 1918~1939년 쌀 선물 가격",
        alternateName: "Incheon Rice Futures Archive",
        description: description,
        url: canonical,
        identifier: manifest.releaseId,
        version: manifest.releaseId,
        creator,
        inLanguage: "ko",
        image,
        isAccessibleForFree: true,
        license: new URL("NOTICE.txt", canonical).href,
        temporalCoverage: days[0] + "/" + days.at(-1),
        spatialCoverage: { "@type": "Place", name: "인천" },
        keywords: [
          "인천미두취인소",
          "미두",
          "쌀 선물",
          "인천기미",
          "미두왕 반복창",
          "일제강점기 물가",
        ],
        variableMeasured: ["쌀 선물 가격(당시 원)", "거래량(석)"],
        measurementTechnique:
          "신문 원지면의 가격표와 시황을 OCR 및 지면 대조로 판독",
        isBasedOn: [
          {
            "@type": "Dataset",
            name: "국립중앙도서관 대한민국 신문아카이브 기사 메타데이터",
            url: source,
            license: source,
            description: "공공누리 제1유형(출처 표시)",
          },
          {
            "@type": "CreativeWork",
            name: "대한민국 신문아카이브 고신문 지면",
            creditText: "이미지 출처: 국립중앙도서관",
            usageInfo: scans,
          },
        ],
        distribution: downloads,
      },
    ],
  };
  const summary = [
    "# 인천 미두 시세록 | Incheon Rice Futures Archive",
    "",
    "> " + description,
    "",
    "- 정식 주소 " + canonical,
    "- 가격 자료 범위 " + days[0] + " ~ " + days.at(-1),
    "- 매일신보·조선신문 " +
      manifest.files.quotes.count +
      "행, 경성일보 " +
      manifest.files.first.count +
      "행. 계열 간 날짜가 겹칩니다.",
    "- 통합 차트 " +
      manifest.files.merged.count +
      "행. 같은 발행일의 인천 선한 전장을 절별로 대조합니다. 거래량은 중복 합산하지 않으며 불일치한 수량은 재판독으로 해소할 수 있을 때만 통합합니다.",
    "- 매일신보·경성일보는 거래일, 조선신문은 발행일 기준입니다. 가격 정수 1,000은 당시 1원(100전)입니다.",
    "- 거래량 단위는 석이며 결측값은 null입니다. 예상 만기와 전환일은 개장 기록과 일정 간격으로 계산한 값입니다.",
    "- 독립운동 연표는 사건일, 신문 기사는 발행일 기준입니다.",
    "- 원자료는 국립중앙도서관 대한민국 신문아카이브입니다. 서지 항목은 신문명, 발행일, 지면, 기사 ID입니다.",
    "- 데이터 활용은 각 원출처의 이용 정책을 따릅니다. Afirework 이용약관은 원자료의 라이선스를 대체하지 않습니다.",
    "- [기사 메타데이터 · 공공누리 제1유형(출처 표시)](" + source + ")",
    "- 고신문 이미지 재사용 시 ‘이미지 출처: 국립중앙도서관’으로 표시하세요. [이용 안내](" +
      scans +
      ")",
    "- 직접 작성한 소스 코드에는 MIT 라이선스를 적용합니다. [라이선스와 출처](" +
      canonical +
      "NOTICE.txt)",
    "- 직접 구축한 연구 데이터와 개발기록은 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)을 따릅니다. 원자료와 외부 인용물은 제외합니다.",
    "- [사이트 이용약관](https://www.afire.work/terms/)",
    "",
    "## 시세 JSON",
    "",
    ...downloads.map((d) => "- [" + d.name + "](" + d.contentUrl + ")"),
    "- [배포 자료 목록](" + canonical + "data/manifest.json)",
    "",
    "## 읽을거리",
    "",
    "- [1919년 거래소 휴회와 재개](" + canonical + "#read-reopening)",
    "- [1925년 선한 시세표 읽기](" + canonical + "#read-sessions)",
    "- [미두시장 폐장과 해산식](" + canonical + "#read-closing)",
    "",
  ];
  writeFileSync("dist/llms.txt", summary.join("\n"));
  const notices = ["react", "react-dom", "scheduler", "lucide-react"].map(
    (name) =>
      name + "\n" + readFileSync("node_modules/" + name + "/LICENSE", "utf8"),
  );
  writeFileSync(
    "dist/NOTICE.txt",
    [read("NOTICE.txt"), readFileSync("LICENSE", "utf8"), ...notices].join(
      "\n\n",
    ),
  );
  return html.replace(
    "</head>",
    () =>
      '<script type="application/ld+json">' +
      JSON.stringify(jsonld).replaceAll("<", "\\u003c") +
      "</script>\n</head>",
  );
}
