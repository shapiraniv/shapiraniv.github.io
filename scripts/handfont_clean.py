"""
First step for the handwriting fonts: from a phone photo of a notebook page to clean letter shapes.

1. ink_of        — divide out the paper (its colour and the uneven light), so 0 = paper, 1 = pen.
2. find_glyphs   — locate each letter: pieces of ink grouped into rows, then into letters by the
                   gaps between them. Order on the page = order of the alphabet.
3. glyph_mask    — inside one letter's small box the ruled line is straight, so it is easy to find:
                   a row of light pixels running the full width of the box. Only that thin band is
                   erased, and only where the ink there is faint; dark pen crossing the line survives.
                   Faint pen elsewhere is kept if it connects to dark pen.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_drawings import paper_of  # noqa: E402


def ink_of(photo_path: Path, rotate: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """
    (ink, darkest): ink 0..1 per pixel, and the darkest channel of the paper-normalised photo.
    rotate: an OpenCV rotation code, for a page photographed sideways.
    """
    im = cv2.imread(str(photo_path))
    if im is None:
        raise FileNotFoundError(photo_path)
    if rotate is not None:
        im = cv2.rotate(im, rotate)
    im = im.astype(np.float32) / 255
    norm = np.clip(im / np.maximum(paper_of(im), 1e-3), 0, 1)
    darkest = norm.min(axis=2)
    ink = np.clip((0.97 - darkest) / 0.7, 0, 1)
    # The pen is warm black (blueness around -0.02 to -0.05, even where faint); the notebook's lines are
    # clearly blue. Anything that blue is line, however dark — e.g. the margin line a letter sits on.
    blueness = norm[..., 0] - norm[..., 2]
    ink *= np.clip((0.07 - blueness) / 0.04, 0, 1)
    return cv2.GaussianBlur(ink, (0, 0), 0.6), darkest


@dataclass
class Glyph:
    x0: int
    y0: int
    x1: int
    y1: int
    row: int


def coarse_pieces(ink: np.ndarray, region: tuple[int, int, int, int]) -> list[tuple[int, int, int, int, float, float]]:
    """Pieces of clear ink inside region, ruled lines taken out: (x0, y0, x1, y1, cx, cy) in page pixels."""
    rx0, ry0, rx1, ry1 = region
    coarse = (ink[ry0:ry1, rx0:rx1] > 0.14).astype(np.uint8)
    # ruled lines are long and straight; letters never are: take those runs out before grouping
    # (thickened first, so a line that runs on a slight slant still counts as straight)
    lines = cv2.morphologyEx(cv2.dilate(coarse, np.ones((4, 1), np.uint8)), cv2.MORPH_OPEN, np.ones((1, 45), np.uint8))
    lines |= cv2.morphologyEx(cv2.dilate(coarse, np.ones((1, 4), np.uint8)), cv2.MORPH_OPEN, np.ones((61, 1), np.uint8))
    coarse &= 1 - cv2.dilate(lines, np.ones((3, 3), np.uint8))
    coarse = cv2.morphologyEx(coarse, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, _, stats, cents = cv2.connectedComponentsWithStats(cv2.dilate(coarse, np.ones((3, 3), np.uint8)))
    return [
        (stats[i][0] + rx0, stats[i][1] + ry0, stats[i][0] + stats[i][2] + rx0, stats[i][1] + stats[i][3] + ry0, cents[i][0] + rx0, cents[i][1] + ry0)
        for i in range(1, n)
        if stats[i][4] >= 12
    ]


def glyphs_from_seeds(ink: np.ndarray, region: tuple[int, int, int, int], seeds: list[tuple[int, int, int, int]], reach: int = 16) -> list[Glyph]:
    """
    Letter boxes from rough hand-marked boxes: every piece of ink goes to the nearest marked box
    (if within `reach` px of it), and each letter's real box is the span of its own pieces.
    So a marked box can be off by several pixels without clipping its letter or taking a neighbour's.
    """
    owned: list[list[tuple]] = [[] for _ in seeds]
    for piece in coarse_pieces(ink, region):
        cx, cy = piece[4], piece[5]
        dists = [max(sx0 - cx, 0, cx - sx1) + max(sy0 - cy, 0, cy - sy1) for sx0, sy0, sx1, sy1 in seeds]
        best = int(np.argmin(dists))
        if dists[best] <= reach:
            owned[best].append(piece)
    glyphs = []
    for i, pieces in enumerate(owned):
        if not pieces:
            raise ValueError(f"marked box {i} {seeds[i]} has no ink near it")
        glyphs.append(Glyph(min(p[0] for p in pieces), min(p[1] for p in pieces), max(p[2] for p in pieces), max(p[3] for p in pieces), 0))
    return glyphs


def find_glyphs(ink: np.ndarray, region: tuple[int, int, int, int], row_bounds: list[int], rtl: bool, gap: int = 9) -> list[Glyph]:
    """
    Letters in reading order inside region (x0, y0, x1, y1). row_bounds: page heights between rows;
    a piece of ink belongs to the row its centre falls in.
    """
    rows = len(row_bounds) + 1
    pieces = coarse_pieces(ink, region)
    row_of = lambda y: sum(y > b for b in row_bounds)  # noqa: E731

    glyphs: list[Glyph] = []
    for r in range(rows):
        members = sorted((p for p in pieces if row_of(p[5]) == r), key=lambda p: p[0])
        groups: list[list[int]] = []
        for x0, y0, x1, y1, _, _ in members:
            if groups and x0 <= groups[-1][2] + gap:
                g = groups[-1]
                groups[-1] = [g[0], min(g[1], y0), max(g[2], x1), max(g[3], y1)]
            else:
                groups.append([x0, y0, x1, y1])
        groups = [g for g in groups if (g[2] - g[0]) * (g[3] - g[1]) >= 120]
        if rtl:
            groups.reverse()
        glyphs += [Glyph(g[0], g[1], g[2], g[3], r) for g in groups]
    return glyphs


def bridge_gaps(mask: np.ndarray, reach: float | None = None) -> np.ndarray:
    """
    Join pieces of one stroke that the photo split apart: wherever two separate pieces come within
    `reach` px of each other, draw the missing bit of stroke between their closest points, at the
    pen's own width. Letters whose parts are meant to stay apart (i's dot, ה's leg) skip this.
    The default reach scales with the pen's width, so a page photographed closer bridges the same gaps.
    """
    mask = mask.astype(np.uint8)
    if not mask.any():
        return mask
    if reach is None:
        pen = np.median(cv2.distanceTransform(mask, cv2.DIST_L2, 3)[mask > 0]) * 2
        reach = max(3.2, 1.4 * pen)
    for _ in range(6):  # joining two pieces can bring a third within reach
        n, labels = cv2.connectedComponents(mask, connectivity=8)
        if n <= 2:
            break
        width = max(2, int(round(np.median(cv2.distanceTransform(mask, cv2.DIST_L2, 3)[mask > 0]) * 2)))
        joined = False
        for i in range(1, n):
            dist, idx = cv2.distanceTransformWithLabels(
                (labels != i).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
            )
            others = (labels > 0) & (labels != i)
            if not others.any():
                continue
            d = np.where(others, dist, np.inf)
            y, x = np.unravel_index(np.argmin(d), d.shape)
            if d[y, x] > reach:
                continue
            # the closest pixel of piece i to (x, y)
            ys, xs = np.nonzero(labels == i)
            k = np.argmin((ys - y) ** 2 + (xs - x) ** 2)
            cv2.line(mask, (int(xs[k]), int(ys[k])), (int(x), int(y)), 1, width)
            joined = True
            break
        if not joined:
            break
    return mask


def skeleton(mask: np.ndarray) -> np.ndarray:
    """The centre line of each stroke, one pixel wide (Zhang-Suen thinning)."""
    img = np.pad(mask.astype(np.uint8), 1)
    while True:
        changed = False
        for step in (0, 1):
            p = [np.roll(np.roll(img, -dy, 0), -dx, 1) for dy, dx in
                 ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))]
            neighbours = sum(p)
            ring = p + [p[0]]
            transitions = sum(((ring[i] == 0) & (ring[i + 1] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                c1, c2 = p[0] * p[2] * p[4], p[2] * p[4] * p[6]
            else:
                c1, c2 = p[0] * p[2] * p[6], p[0] * p[4] * p[6]
            remove = (img == 1) & (neighbours >= 2) & (neighbours <= 6) & (transitions == 1) & (c1 == 0) & (c2 == 0)
            if remove.any():
                img[remove] = 0
                changed = True
        if not changed:
            return img[1:-1, 1:-1]


def pen_width(mask: np.ndarray) -> float:
    """Typical stroke width: twice the distance from a stroke's centre line to its edge."""
    dist = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 3)
    centre = skeleton(mask) > 0
    return float(np.median(dist[centre]) * 2) if centre.any() else 2.0


def even_out(mask: np.ndarray, floor: float = 0.75) -> np.ndarray:
    """Where a stroke thins out (a lightly pressed bit), widen it to at least `floor` x the usual pen width."""
    mask = mask.astype(np.uint8)
    if not mask.any():
        return mask
    width = pen_width(mask)
    radius = max(1, int(round(width * floor / 2)))
    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 3)
    thin = (skeleton(mask) > 0) & (dist < radius)
    stamp = cv2.dilate(thin.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1)))
    return mask | stamp


def close_ends(mask: np.ndarray, reach_widths: float = 3.0) -> np.ndarray:
    """
    Join a stroke's loose ends that nearly meet (a corner that should close, like ם's bottom left).
    Only for letters where that is wanted: in an e or a c the open ends are part of the letter.
    """
    mask = mask.astype(np.uint8)
    centre = skeleton(mask)
    if not centre.any():
        return mask
    count = cv2.filter2D(centre, -1, np.ones((3, 3), np.float32), borderType=cv2.BORDER_CONSTANT) - centre
    ends = np.argwhere((centre == 1) & (count == 1))
    reach = reach_widths * pen_width(mask)
    width = max(2, int(round(pen_width(mask))))
    used = set()
    for i in range(len(ends)):
        if i in used:
            continue
        best, best_d = None, reach
        for j in range(i + 1, len(ends)):
            d = float(np.hypot(*(ends[i] - ends[j])))
            if j not in used and 2 < d < best_d:
                best, best_d = j, d
        if best is not None:
            (y0, x0), (y1, x1) = ends[i], ends[best]
            cv2.line(mask, (int(x0), int(y0)), (int(x1), int(y1)), 1, width)
            used |= {i, best}
    return mask


def drop_edge_specks(mask: np.ndarray) -> np.ndarray:
    """
    Leftover bits of ruled line sit at the edge of a letter's box: small pieces touching the box edge
    are dropped before gaps are bridged, so they are never joined onto the letter (the line under G).
    A letter's own small parts (an i's dot) sit inside the box and are kept.
    """
    mask = mask.astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n <= 2:
        return mask
    h, w = mask.shape
    biggest = stats[1:, cv2.CC_STAT_AREA].max()
    for i in range(1, n):
        x, y, bw, bh, area = stats[i]
        touches = x == 0 or y == 0 or x + bw == w or y + bh == h
        if touches and area < biggest * 0.08:
            mask[labels == i] = 0
    return mask


def glyph_mask(ink: np.ndarray, darkest: np.ndarray, g: Glyph, pad: int = 6, bridge: bool = True, close: bool = False, floor: float = 0.75) -> tuple[np.ndarray, int, int]:
    """Clean pen mask of one letter, and the page position of its top-left corner."""
    x0, y0 = max(g.x0 - pad, 0), max(g.y0 - pad, 0)
    x1, y1 = g.x1 + pad, g.y1 + pad
    crop_ink = ink[y0:y1, x0:x1].copy()
    crop_d = darkest[y0:y1, x0:x1]

    # Ruled lines near the letter: "line grey" pixels (darker than paper, lighter than pen) that form
    # long, nearly straight runs across a strip of page wider than the box. Thickened across first,
    # so a line on a slight slant still forms one run. Only faint ink on them is erased.
    m = 45
    sx0, sy0 = max(x0 - m, 0), max(y0 - m, 0)
    strip = darkest[sy0 : y1 + m, sx0 : x1 + m]
    grey = ((strip > 0.42) & (strip < 0.985)).astype(np.uint8)  # down to the faintest lines
    horiz = cv2.morphologyEx(cv2.dilate(grey, np.ones((3, 1), np.uint8)), cv2.MORPH_OPEN, np.ones((1, 61), np.uint8))
    vert = cv2.morphologyEx(cv2.dilate(grey, np.ones((1, 3), np.uint8)), cv2.MORPH_OPEN, np.ones((61, 1), np.uint8))
    # a letter's strokes cut a line into pieces; the pieces on either side still belong to one line
    horiz = cv2.morphologyEx(horiz, cv2.MORPH_CLOSE, np.ones((1, 41), np.uint8))
    vert = cv2.morphologyEx(vert, cv2.MORPH_CLOSE, np.ones((41, 1), np.uint8))
    # Faint lines break into short dashes, which the long-run test misses; on those, a whole row of
    # the strip being mostly line grey gives the line away (they are straight over this short span).
    rows = (grey.mean(axis=1) > 0.5).astype(np.uint8)[:, None] * np.ones((1, grey.shape[1]), np.uint8)
    on_line = cv2.dilate(horiz | vert | rows, np.ones((2, 2), np.uint8))[y0 - sy0 : y1 - sy0, x0 - sx0 : x1 - sx0] > 0
    on_line = on_line[: crop_ink.shape[0], : crop_ink.shape[1]]
    # Take the line's own darkness away rather than erasing: pen and line darken the page together
    # (light through both: (1 - ink) = (1 - line) * (1 - pen)), so pen = 1 - (1 - ink) / (1 - line).
    # The line's darkness is read off nearby stretches of plain line. Where the pen rides along or
    # crosses a line, the page is darker than line alone, so the pen survives — letters keep the
    # tops and bottoms that sit on the lines.
    strip_ink = ink[sy0 : y1 + m, sx0 : x1 + m]
    strip_line = cv2.dilate(horiz | vert | rows, np.ones((2, 2), np.uint8)) > 0
    plain = strip_line & (strip_ink < 0.45)
    line_level = float(np.percentile(strip_ink[plain], 95)) if plain.sum() > 20 else 0.2
    pen_on_line = 1 - (1 - crop_ink[on_line]) / (1 - line_level)
    # what is left of a plain line is a faint haze; on a line only clearer pen counts
    crop_ink[on_line] = np.where(pen_on_line > 0.12, pen_on_line, 0)

    weak = (crop_ink > 0.04).astype(np.uint8)
    n, labels = cv2.connectedComponents(weak, connectivity=8)
    keep = np.zeros(n, bool)
    keep[np.unique(labels[crop_ink > 0.16])] = True
    keep[0] = False
    mask = keep[labels].astype(np.uint8)
    # bridge the few pixels a faint stroke lost where it crossed a ruled line
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 2), np.uint8))
    mask = drop_edge_specks(mask)
    if bridge:
        mask = bridge_gaps(mask)
    if close:
        mask = close_ends(mask)
    mask = even_out(mask, floor)
    return mask, x0, y0
