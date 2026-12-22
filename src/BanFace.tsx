import { asset } from "./data";

// 매일신보 1921.01.16 3면 10단
export const portraitId = "CNTS-00094117692";
const image = asset("/clippings/" + portraitId + ".webp");

export function BanFace() {
  return (
    <i
      className="ban-face"
      aria-hidden="true"
      style={{ backgroundImage: `url("${image}")` }}
    />
  );
}
