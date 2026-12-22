import { useEffect, useRef, useState, type ImgHTMLAttributes } from "react";
import { asset } from "./data";
import { plateFor, readPlate, type Slice } from "./plates";

type Props = ImgHTMLAttributes<HTMLImageElement> & {
  path: string;
  alt: string;
};

export function PlateImage({ path, ...props }: Props) {
  const plate = plateFor(path);
  if (!plate) return <img {...props} src={asset("/" + path)} />;
  return <Packed key={path} plate={plate} {...props} />;
}

function Packed({ plate, ...props }: Omit<Props, "path"> & { plate: Slice }) {
  const ref = useRef<HTMLImageElement>(null);
  const [src, setSrc] = useState<string>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const request = new AbortController();
    let objectUrl: string | undefined;
    const details =
      props.loading === "lazy" ? ref.current?.closest("details") : null;
    function load() {
      if (details && !details.open) return;
      details?.removeEventListener("toggle", load);
      readPlate(plate, request.signal)
        .then((blob) => {
          if (request.signal.aborted) return;
          objectUrl = URL.createObjectURL(blob);
          setSrc(objectUrl);
        })
        .catch(() => {
          if (!request.signal.aborted) setFailed(true);
        });
    }
    if (details && !details.open) details.addEventListener("toggle", load);
    else load();
    return () => {
      request.abort();
      details?.removeEventListener("toggle", load);
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [plate, props.loading]);
  if (failed)
    return (
      <span role="alert">지면을 불러오지 못했습니다. 다시 열어 주세요.</span>
    );
  return (
    <img
      ref={ref}
      {...props}
      src={src}
      style={src ? undefined : { visibility: "hidden" }}
    />
  );
}
