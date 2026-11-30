"""Tell which exact sign it is, by comparing it with reference pictures of every sign.

The spotter finds a sign and its group (by shape and colour); this compares the
crop with the reference signs of that group and returns the closest sign number.
Reference pictures live in a local folder (data/signs/<group>/<number>.png with
an index.json of names); without it the kit still works and reports only groups.
"""
from __future__ import annotations

import json
import os
from typing import Optional

import numpy as np

SIZE = 32
GROUP_FOLDERS = {"warning": ["warning"], "give_way": ["warning"], "prohibition": ["prohibition"],
                 "mandatory": ["mandatory"], "stop": ["prohibition"]}


def tight(img: np.ndarray) -> np.ndarray:
    """Crop a reference picture to the sign itself, the way the spotter crops signs on the road."""
    import cv2

    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    ink = (hsv[..., 1] > 60) | (hsv[..., 2] < 120)  # coloured or dark: anything but the white page
    ys, xs = np.nonzero(ink)
    if len(xs) < 20:
        return img
    return img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def variants(img: np.ndarray, n: int, seed: int = 0) -> list:
    """Copies of a reference sign as a camera might see it: tilted, small, blurred, darker or brighter."""
    import cv2

    rng = np.random.default_rng(seed)
    h, w = img.shape[:2]
    out = [img]
    for _ in range(n):
        d = 0.12 * w
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        dst = np.float32([[rng.uniform(0, d), rng.uniform(0, d)], [w - rng.uniform(0, d), rng.uniform(0, d)],
                          [w - rng.uniform(0, d), h - rng.uniform(0, d)], [rng.uniform(0, d), h - rng.uniform(0, d)]])
        im = cv2.warpPerspective(img, cv2.getPerspectiveTransform(src, dst), (w, h), borderMode=cv2.BORDER_REPLICATE)
        s = int(rng.choice([20, 28, 40, 64]))
        im = cv2.resize(cv2.resize(im, (s, s), interpolation=cv2.INTER_AREA), (96, 96))
        if rng.random() < 0.6:
            im = cv2.GaussianBlur(im, (3, 3), 0)
        im = np.clip(im.astype(float) * rng.uniform(0.65, 1.25) + rng.normal(0, 6, im.shape), 0, 255).astype(np.uint8)
        out.append(im)
    return out


# where the symbol sits inside each sign shape (x0, y0, x1, y1 as shares of the sign)
SYMBOL_BOX = {"triangle": (0.28, 0.42, 0.72, 0.86), "circle": (0.2, 0.2, 0.8, 0.8)}
SHAPE_OF = {"warning": "triangle", "give_way": "triangle", "prohibition": "circle", "mandatory": "circle",
            "stop": "circle"}


def hog(gray: np.ndarray, cell: int = 8, bins: int = 9) -> np.ndarray:
    """Histogram of oriented gradients in plain numpy (cells of 8 px, blocks of 2x2 cells),
    so it works with any OpenCV build."""
    g = gray.astype(np.float32)
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]
    gy[1:-1, :] = g[2:, :] - g[:-2, :]
    mag = np.hypot(gx, gy)
    ang = (np.degrees(np.arctan2(gy, gx)) + 180.0) % 180.0
    ny, nx = g.shape[0] // cell, g.shape[1] // cell
    b = np.minimum((ang / (180.0 / bins)).astype(int), bins - 1)
    hist = np.zeros((ny, nx, bins), np.float32)
    for i in range(ny):
        for j in range(nx):
            sl = (slice(i * cell, (i + 1) * cell), slice(j * cell, (j + 1) * cell))
            hist[i, j] = np.bincount(b[sl].ravel(), weights=mag[sl].ravel(), minlength=bins)
    blocks = []
    for i in range(ny - 1):
        for j in range(nx - 1):
            v = hist[i:i + 2, j:j + 2].ravel()
            blocks.append(v / (np.linalg.norm(v) + 1e-6))
    return np.concatenate(blocks)


def features(img: np.ndarray, shape: str = "circle") -> np.ndarray:
    """The sign's symbol: its gradients (HOG) and a tiny grey thumbnail, both normalised."""
    import cv2

    im = cv2.resize(img, (96, 96), interpolation=cv2.INTER_AREA)
    x0, y0, x1, y1 = (int(v * 96) for v in SYMBOL_BOX[shape])
    gray = cv2.cvtColor(cv2.resize(im[y0:y1, x0:x1], (SIZE, SIZE), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    h = hog(gray)
    thumb = cv2.resize(gray, (12, 12), interpolation=cv2.INTER_AREA).astype(float).ravel()
    thumb = (thumb - thumb.mean()) / (thumb.std() + 1e-6)
    f = np.concatenate([h / (np.linalg.norm(h) + 1e-6), 0.6 * thumb / (np.linalg.norm(thumb) + 1e-6)])
    return f / (np.linalg.norm(f) + 1e-6)


class SignIdentifier:
    def __init__(self, ref_dir: str = os.path.join("data", "signs"), min_score: float = 0.5, copies: int = 24):
        import cv2

        self.min_score = min_score
        self.refs: dict[str, list] = {}  # folder -> [(code, features)]
        self.names: dict[int, str] = {}
        if not os.path.isdir(ref_dir):
            return
        idx = os.path.join(ref_dir, "index.json")
        if os.path.exists(idx):
            with open(idx, encoding="utf-8") as f:
                for r in json.load(f):
                    if r.get("code") is not None:
                        self.names[r["code"]] = r.get("name_ar", "")
        for folder in ("warning", "prohibition", "mandatory"):  # the groups the spotter can see
            path = os.path.join(ref_dir, folder)
            if not os.path.isdir(path):
                continue
            for fn in os.listdir(path):
                stem = fn[:-4]
                if fn.endswith(".png") and stem.isdigit():
                    img = cv2.imread(os.path.join(path, fn))
                    if img is not None:
                        img = tight(img)
                        shape = "triangle" if folder == "warning" else "circle"
                        for v in variants(img, copies, seed=int(stem)):
                            self.refs.setdefault(folder, []).append((int(stem), features(v, shape)))

    @property
    def ready(self) -> bool:
        return bool(self.refs)

    def identify(self, crop: np.ndarray, group: str) -> Optional[tuple[int, float]]:
        """(sign number, similarity) or None when nothing is close enough."""
        if group == "stop":
            return (125, 1.0)
        cands = [r for folder in GROUP_FOLDERS.get(group, []) for r in self.refs.get(folder, [])]
        if not cands or crop.size == 0:
            return None
        f = features(crop, SHAPE_OF.get(group, "circle"))
        codes = np.array([c for c, _ in cands])
        sims = np.stack([g for _, g in cands]) @ f
        best = {}
        for c, s in zip(codes, sims):  # best match per sign, then vote among the top few
            best[c] = max(best.get(c, -1.0), float(s))
        code, score = max(best.items(), key=lambda x: x[1])
        return (int(code), round(score, 3)) if score >= self.min_score else None
