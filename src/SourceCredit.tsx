export function SourceCredit({
  kind = "both",
}: {
  kind?: "image" | "metadata" | "both";
}) {
  return (
    <small className="source-credit">
      {kind !== "metadata" && (
        <a
          href="https://www.nl.go.kr/newspaper/introduce.do"
          target="_blank"
          rel="noreferrer"
        >
          이미지 출처: 국립중앙도서관
        </a>
      )}
      {kind !== "image" && (
        <a
          href="https://www.nl.go.kr/newspaper/dataset.do"
          target="_blank"
          rel="noreferrer"
        >
          {kind === "metadata" && "국립중앙도서관 대한민국 신문아카이브 · "}
          기사 메타데이터 · 공공누리 제1유형(출처 표시)
        </a>
      )}
      <strong>데이터 활용은 각 원출처의 이용 정책을 따릅니다.</strong>
    </small>
  );
}
