import { useEffect, useRef, useState } from "react";
import { asset, type Quote } from "./data";
import { sha256 } from "./plates";

const methods = {
  paired: "조선신문·경성일보 판독 일치",
  digits: "숫자열·자릿수 판독 일치",
  review: "거래량 열 재판독",
  pending: "거래량 판독 보류",
};

export function VolumeProof({ row, label }: { row: Quote; label?: string }) {
  const [open, setOpen] = useState(false);
  if (!row.volumeProof || !row.volumeMethod || !row.volumeRect) return null;
  const [left, top, right, bottom] = row.volumeRect;
  const height = Math.min(
    544,
    Math.ceil((bottom - top) * Math.min(1, 48 / (right - left))),
  );
  return (
    <details
      className="extra-series volume-proof"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary>{label && label + " "}거래량 원문 보기 · 出來高</summary>
      {open && (
        <div>
          <Column proof={row.volumeProof} height={height} />
          <p>
            표 전체 거래량
            <br />
            <strong>
              {row.volume == null ? "—" : row.volume.toLocaleString() + " 석"}
            </strong>
            <br />
            <br />
            {methods[row.volumeMethod]}
          </p>
        </div>
      )}
    </details>
  );
}

// Fixed-size cells in the same order as the source ledger.
function Column({
  proof: [sheet, index],
  height,
}: {
  proof: NonNullable<Quote["volumeProof"]>;
  height: number;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const request = new AbortController();
    const { signal } = request;
    async function draw() {
      const response = await fetch(asset("/data/volume-" + sheet + ".webp"), {
        signal,
      });
      const data = await response.arrayBuffer();
      if (!response.ok || !(await sha256(data)).startsWith(sheet))
        throw Error("거래량 지면 불일치");
      const crop = await createImageBitmap(
        new Blob([data], { type: "image/webp" }),
        (index % 50) * 48,
        Math.floor(index / 50) * 544,
        48,
        544,
      );
      if (!signal.aborted && ref.current) {
        const canvas = ref.current;
        const ctx = canvas.getContext("2d")!;
        ctx.drawImage(crop, 0, 0);
      }
      crop.close();
    }
    draw().catch(() => {
      if (!signal.aborted) setFailed(true);
    });
    return () => request.abort();
  }, [sheet, index]);
  return failed ? (
    <span role="alert">거래량 지면을 불러오지 못했습니다.</span>
  ) : (
    <canvas
      ref={ref}
      width="48"
      height={height}
      role="img"
      aria-label="해당 지면의 거래량 열"
    />
  );
}
