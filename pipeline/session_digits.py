"""Create price candidates for review. The header, date and market still need a visual check.
The printed columns run low/high/close/open from left to right.
"""

import json
from pathlib import Path

import cv2 as c
import numpy as np
import torch

from pipeline.export import rows
from pipeline.glyphs import build, normalize
from pipeline.session_scan import OUT as folder

torch.set_num_threads(3)
c.setNumThreads(1)


def run():
    src = sorted(
        [
            r
            for f in folder.glob("*.json")
            if (r := json.loads(f.read_text())).get("rect") and r["style"] != 0
        ],
        key=lambda r: r["pub"],
    )
    labs = {
        r["id"]: "".join(r[k] for k in ["low", "high", "close", "open"])
        for r in rows("records/restored.csv")
        if r["kind"] == "table" and r["quality"] == "draft" and r["pub"] >= "1922"
    }

    def prep(r):
        a = normalize(c.imread(str(folder / (r["id"] + ".png")), 0))
        x, y = r["x"] - r["rect"][0], r["y"] - r["rect"][1]
        x += 40 if r["style"] == 2 else 37
        return np.pad(a, 50), x + 50, y + 50

    def patch(r, dx, dy):
        a, x, y = r
        return np.array(
            [
                c.resize(
                    a[
                        y + dy + v - 16 : y + dy + v + 16,
                        x + dx + round(j * 36.7) - 17 : x + dx + round(j * 36.7) + 17,
                    ],
                    (24, 24),
                    interpolation=c.INTER_AREA,
                )
                for j in range(4)
                for v in [-23, 8, 55, 86]
            ]
        )

    images = [prep(r) for r in src]
    allx = np.vstack(
        [
            patch(im, dx, dy)
            for im in images
            for dx, dy in [(0, 0), (0, 3), (0, -3), (3, 0), (-3, 0)]
        ]
    )
    pred = []
    for seed in [4511, 4512]:
        np.random.seed(seed)
        torch.manual_seed(seed)
        train = [
            (
                patch(im, np.random.randint(-5, 6), np.random.randint(-5, 6)),
                list(map(int, labs[r["id"]])),
            )
            for _ in range(12)
            for r, im in zip(src, images)
            if r["id"] in labs
        ]
        device = "mps" if torch.backends.mps.is_available() else "cpu"
        x = torch.tensor(np.vstack([a for a, b in train])[:, None], device=device)
        y = torch.tensor(np.array([b for a, b in train]).reshape(-1), device=device)
        model = build().to(device)
        opt = torch.optim.AdamW(model.parameters(), lr=0.002)
        for epoch in range(13):
            if epoch == 9:
                opt.param_groups[0]["lr"] = 0.0003
            for ix in torch.randperm(len(x), device=device).split(256):
                a = x[ix]
                loss = torch.nn.functional.cross_entropy(
                    model(a + torch.randn_like(a) * 0.09), y[ix]
                )
                opt.zero_grad()
                loss.backward()
                opt.step()
        print(seed, loss.item(), flush=True)
        with torch.no_grad():
            p = (
                torch.cat(
                    [
                        model.eval().cpu()(a).softmax(1)
                        for a in torch.tensor(allx[:, None]).split(512)
                    ]
                )
                .numpy()
                .reshape(len(src), 5, 16, -1)
                .mean(1)
            )
            pred.append(p)
    v = np.array(pred)
    conf = v.min(0).max(-1)
    val = v.mean(0).argmax(-1)
    data = {}
    for r, l, w in zip(src, val, conf):
        s = "".join(map(str, l))
        if len(s) != 16:
            continue
        a, b, k, o = [int(s[i : i + 4]) for i in range(0, 16, 4)]
        data[r["id"]] = dict(
            code=s,
            min=round(float(w.min()), 3),
            ok=1200 <= a <= min(k, o) <= max(k, o) <= b <= 4400 and b - a < 220,
            **r,
        )
    Path(".cache/session-candidates.json").write_text(json.dumps(data))
    print(
        len(data),
        [
            sum(r["ok"] and r["min"] > p for r in data.values())
            for p in [0.3, 0.6, 0.8, 0.95, 0.98]
        ],
    )


if __name__ == "__main__":
    run()
