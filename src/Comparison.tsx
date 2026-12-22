import { price, type Quote } from "./data";
import { matchLabel, turnoverLabel } from "./merged";
import { VolumeProof } from "./VolumeProof";

export function Comparison({
  row,
  chosen,
  select,
}: {
  row: Quote;
  chosen: boolean;
  select: (c: boolean) => void;
}) {
  const pair = row.compare!;
  return (
    <div className="comparison">
      <div className="switch-paper">
        <button aria-pressed={!chosen} onClick={() => select(false)}>
          경성일보
        </button>
        <button aria-pressed={chosen} onClick={() => select(true)}>
          조선신문
        </button>
        <small>{matchLabel(row)}</small>
      </div>
      <details className="extra-series">
        <summary>
          두 지면 대조
          {pair.added?.length ? " · " + pair.added.length + "개 절 보완" : ""}
          {pair.disputed?.length
            ? " · " + pair.disputed.length + "개 절 보류"
            : ""}
        </summary>
        <table>
          <thead>
            <tr>
              <th>절</th>
              <th>경성일보</th>
              <th>조선신문</th>
              <th>통합</th>
            </tr>
          </thead>
          <tbody>
            {pair.chosen.sections.map((v, i) => (
              <tr key={i} data-held={pair.disputed?.includes(i + 1)}>
                <td>{i + 1}</td>
                <td>{price(pair.keijo.sections[i] ?? null)}</td>
                <td>{price(v)}</td>
                <td>{price(row.sections[i] ?? null)}</td>
              </tr>
            ))}
            <tr>
              <th>석</th>
              {[pair.keijo, pair.chosen, row].map((q, i) => (
                <td key={i}>{q.volume?.toLocaleString() ?? "—"}</td>
              ))}
            </tr>
          </tbody>
        </table>
        <p>
          위 두 열은 신문별 초벌 판독입니다.{" "}
          {pair.match === "opening"
            ? "공통으로 읽힌 제1절만 일치해 다른 절의 연결은 잠정적입니다."
            : pair.disputed?.length
              ? "서로 다른 절은 통합 시세에서 비웠습니다."
              : ""}
        </p>
      </details>
    </div>
  );
}
export function TurnoverEvidence({ row }: { row: Quote }) {
  const pair = row.compare;
  if (!pair) return <VolumeProof row={row} />;
  return (
    <>
      {pair.turnover && (
        <p className="unitnote">거래량 · {turnoverLabel(row)}</p>
      )}
      <VolumeProof row={pair.keijo} label="경성일보" />
      <VolumeProof row={pair.chosen} label="조선신문" />
    </>
  );
}
