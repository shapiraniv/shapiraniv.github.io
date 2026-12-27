"""
Lift the pencil drawings off the notebook photos.

What goes in:  phone photos of notebook pages (.sketch-sources/*.jpg, not committed).
What comes out: one transparent image per drawing (public/img/notebook/<name>.webp, not committed).

These are tracing references, not site art: the sketches on the site are redrawn as vectors
(src/components/sketches/), and the working page /en/mock/trace/ lays each redraw over its
reference to check it follows the original's lines. One unit in a sketch = 2 px of its reference.

Nothing is redrawn here. For each drawing the script:
  1. cuts the drawing out of the photo,
  2. divides out the paper (its colour, and the uneven light across the page),
  3. removes the notebook's ruled lines (thin, bluish, running one way across the page)
     by filling them in from the pixels on either side, so strokes that cross a line survive,
  4. turns "how dark is this pixel" into transparency, so only pencil is left.

Run:  python scripts/extract_drawings.py            (all drawings)
      python scripts/extract_drawings.py room cow   (only these)
"""

import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / ".sketch-sources"
OUT = ROOT / "public" / "img" / "notebook"

INK = (38, 38, 43)  # graphite colour for the pencil-only drawings
SCALE = 2  # output is enlarged for sharper edges on dense screens

# crop = (left, top, right, bottom) in the photo.
# lines = which way the ruled lines run in the photo: "h" or "v".
# turn  = quarter turns to stand the drawing upright: "cw", "ccw" or None.
# color = keep the coloured pencil (otherwise everything becomes graphite).
# erase = polygons (photo coordinates) to blank: neighbouring drawings or margin notes.
JOBS = [
    dict(name="heads", src="1.jpg", crop=(205, 120, 660, 1325), lines="h", color=True, floor=0.1),
    dict(name="book", src="2.jpg", crop=(95, 240, 720, 1270), lines="h"),
    dict(name="scope", src="3.jpg", crop=(110, 225, 715, 930), lines="h", color=True, floor=0.1),
    dict(name="room", src="4.jpg", crop=(55, 320, 890, 1060), lines="h", gain=1.7),
    dict(name="peek", src="5.jpg", crop=(265, 75, 745, 580), lines="v", turn="ccw", gain=1.6),
    dict(name="curly", src="5.jpg", crop=(305, 845, 710, 1260), lines="v", turn="ccw", gain=1.5),
    dict(name="foot-arm", src="6.jpg", crop=(365, 75, 970, 648), lines="v", gain=1.9,
         erase=[[(760, 612), (970, 612), (970, 648), (760, 648)]]),
    dict(name="foot-hand", src="6.jpg", crop=(685, 625, 1060, 890), lines="v", gain=1.9),
    dict(name="runner", src="7.jpg", crop=(250, 500, 805, 885), lines="v", turn="cw", gain=1.8,
         erase=[[(692, 500), (805, 500), (805, 648), (692, 648)]]),
    dict(name="leaf", src="7.jpg", crop=(350, 115, 850, 415), lines="v", turn="cw", gain=1.8),
    dict(name="portal", src="8.jpg", crop=(70, 100, 700, 1330), lines="v", gain=1.9),
]


def paper_of(im: np.ndarray) -> np.ndarray:
    """Estimate the bare paper under the drawing (colour + lighting), per pixel."""
    k = 61
    rough = cv2.morphologyEx(im, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    rough = cv2.GaussianBlur(rough, (0, 0), k / 3)
    # Average only over pixels that look like paper, so dark pencil does not drag it down.
    is_paper = (im.min(axis=2) > 0.9 * rough.min(axis=2)).astype(np.float32)

    def paper_average(sigma: float) -> tuple[np.ndarray, np.ndarray]:
        num = cv2.GaussianBlur(im * is_paper[..., None], (0, 0), sigma)
        den = cv2.GaussianBlur(is_paper, (0, 0), sigma)[..., None]
        return num / np.maximum(den, 1e-3), den

    near, coverage = paper_average(40)
    far, _ = paper_average(150)
    # Inside big shaded areas there is no paper nearby: fade to the wide average there.
    # Fading (not switching) matters: a hard switch leaves a visible blotch edge.
    trust = np.clip(coverage / 0.5, 0, 1)
    return trust * near + (1 - trust) * far


def ruled_lines(norm: np.ndarray, direction: str) -> np.ndarray:
    """Mask of the notebook's ruled lines: bluish, light, thin, and long in one direction."""
    bluish = (norm[..., 0] - norm[..., 2]) > 0.025  # BGR: blue minus red
    light = norm.min(axis=2) > 0.68  # coloured pencil (teal, blue) is darker than a ruled line
    candidate = (bluish & light).astype(np.uint8)
    along = (1, 21) if direction == "h" else (21, 1)
    across = (7, 1) if direction == "h" else (1, 7)
    thick = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, np.ones(across, np.uint8))
    thin = candidate & ~cv2.dilate(thick, np.ones((3, 3), np.uint8))
    lines = cv2.morphologyEx(thin, cv2.MORPH_OPEN, np.ones(along, np.uint8))
    return cv2.dilate(lines, np.ones((3, 3), np.uint8))


def extract(job: dict) -> None:
    photo = cv2.imread(str(SOURCES / job["src"]))
    if photo is None:
        raise FileNotFoundError(f"{job['name']}: missing photo {job['src']} in {SOURCES}")

    im = photo.astype(np.float32) / 255
    x0, y0, x1, y1 = job["crop"]

    norm = np.clip(im[y0:y1, x0:x1] / np.maximum(paper_of(im[y0:y1, x0:x1]), 1e-3), 0, 1)

    for poly in job.get("erase", []):
        pts = np.array([[px - x0, py - y0] for px, py in poly], np.int32)
        cv2.fillPoly(norm, [pts], (1.0, 1.0, 1.0))

    norm8 = (norm * 255).astype(np.uint8)
    lines = ruled_lines(norm, job["lines"])
    norm8 = cv2.inpaint(norm8, lines * 255, 4, cv2.INPAINT_TELEA)
    norm8 = cv2.bilateralFilter(norm8, 5, 18, 2)  # calm the JPEG blocks, keep stroke edges

    turn = job.get("turn")
    if turn == "cw":
        norm8 = cv2.rotate(norm8, cv2.ROTATE_90_CLOCKWISE)
    elif turn == "ccw":
        norm8 = cv2.rotate(norm8, cv2.ROTATE_90_COUNTERCLOCKWISE)

    h, w = norm8.shape[:2]
    norm = cv2.resize(norm8, (w * SCALE, h * SCALE), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255

    floor = job.get("floor", 0.07)  # darkness below this is paper grain, not pencil
    gain = job.get("gain", 1.35)  # pencil on a photo is grey; bring it back toward how it reads on paper

    if job.get("color"):
        # Paper is never perfectly neutral after step 2; without this, faint pink or yellow
        # blotches survive. Only clearly coloured pixels keep their colour.
        chroma = norm.max(axis=2) - norm.min(axis=2)
        keep = np.clip((chroma - 0.07) / 0.12, 0, 1)[..., None]
        norm = keep * norm + (1 - keep) * norm.mean(axis=2, keepdims=True)

        dark = np.clip((1 - norm.min(axis=2) - floor) / (1 - floor), 0, 1)
        alpha = np.clip(dark * gain, 0, 1)
        toned = np.clip(1 - (1 - norm) * gain, 0, 1)
        # Choose the colour that, laid over white at this transparency, gives back the toned photo.
        rgb = np.clip((toned - (1 - alpha[..., None])) / np.maximum(alpha[..., None], 1e-3), 0, 1)
        rgb = rgb[..., ::-1]  # BGR -> RGB
    else:
        # Read darkness from the blue channel: graphite is equally dark in every channel,
        # while whatever is left of a blue ruled line is almost invisible in blue.
        dark = np.clip((1 - norm[..., 0] - floor) / (1 - floor), 0, 1)
        alpha = np.clip(dark * gain, 0, 1)
        rgb = np.broadcast_to(np.array(INK, np.float32) / 255, norm.shape).copy()

    # Trim to the drawing, with a little air around it.
    ys, xs = np.where(alpha > 0.12)
    if len(xs) == 0:
        raise ValueError(f"{job['name']}: nothing left after extraction — check the crop")
    pad = 12
    left, right = max(xs.min() - pad, 0), min(xs.max() + pad, alpha.shape[1])
    top, bottom = max(ys.min() - pad, 0), min(ys.max() + pad, alpha.shape[0])

    rgba = np.dstack([rgb, alpha])[top:bottom, left:right]
    out = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    OUT.mkdir(parents=True, exist_ok=True)
    out.save(OUT / f"{job['name']}.webp", quality=90, method=6)
    print(f"  {job['name']}: {out.width}x{out.height}")


def main() -> None:
    wanted = set(sys.argv[1:])
    unknown = wanted - {job["name"] for job in JOBS}
    if unknown:
        raise SystemExit(f"Unknown drawing(s): {', '.join(sorted(unknown))}")

    jobs = [job for job in JOBS if not wanted or job["name"] in wanted]
    for i, job in enumerate(jobs, 1):
        print(f"[{i}/{len(jobs)}] {job['name']} from {job['src']}")
        extract(job)


if __name__ == "__main__":
    main()
