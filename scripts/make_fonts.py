"""
Build Niv's three handwriting fonts from photos of his alphabet pages.

What goes in:  .sketch-sources/hand-en.jpg, hand-he.jpg, hand-extra.jpg (not committed: raw photos stay private).
What comes out: public/fonts/niv-hand-latin.woff2           English
                public/fonts/niv-hand-hebrew.woff2          Hebrew, print ("formal")
                public/fonts/niv-hand-hebrew-cursive.woff2  Hebrew, cursive

For each letter:
  1. its box on the page (found automatically for English; measured by hand for Hebrew, whose
     letters sit too close together to separate reliably),
  2. a clean pen mask inside that box (handfont_clean.glyph_mask: paper and ruled lines removed),
  3. enlarged 8x and smoothed, then traced into outlines,
  4. placed on its row's baseline (fitted through the bottoms of the letters in that row), so every
     letter keeps the height and the dip below the line it had on paper.

A third page (.sketch-sources/hand-extra.jpg, photographed sideways) adds digits, ? ! @ & ( ) [ ] { },
the arrows, and ך in print and cursive. Simple punctuation (. , ' : ; - – — · /) is drawn from the
pen's own stroke width.

Run:  python scripts/make_fonts.py
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.timeTools import timestampNow
from fontTools.pens.ttGlyphPen import TTGlyphPen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from handfont_clean import Glyph, find_glyphs, glyph_mask, glyphs_from_seeds, ink_of  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / ".sketch-sources"
OUT = ROOT / "public" / "fonts"
UP = 8  # enlargement before tracing
CHECK_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else None  # optional: where to write check sheets

# Letters whose parts are meant to stay apart: never join their pieces.
APART = set("ij?!:;הק")
# Letters whose stroke ends should meet where they nearly do (Niv's notes): (font, letters).
CLOSE = {"latin": set("A"), "print": set("םן"), "cursive": set("ל")}
# Letters drawn on paper at a different size from their neighbours, set to another letter's height.
SAME_HEIGHT_AS = {"print": {"כ": "ם"}, "cursive": {}}

# Letters with a lightly drawn stroke that should come out as heavy as the rest: how far their thin
# spots are widened, as a share of the usual pen width (everything else: 0.75).
FULL_WEIGHT = {"5": 1.0}

# Height of the digits, in font units (capitals are 700). On paper they stand as tall as capitals.
DIGIT_HEIGHT = 600
# Letters that dip a little below the line on paper but should stand on it (Niv's notes).
SIT_ON_LINE = {"latin": set("S"), "print": set(), "cursive": set()}
# Stray marks on the English page that are not letters: (x0, y0, x1, y1) page boxes to skip.
EN_SKIP = [(630, 490, 690, 550)]

# The extras page, read upright: what each mark is, row by row, left to right; None = crossed out.
EXTRA_ROWS = [
    list("0123456789"),
    ["?", "!", "@", None, "&", "(", ")", None],
    ["→", "←", "[", "]", "{", "}"],
    ["ך:cursive", "ך:print", None],
]

LATIN_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LATIN_LOWER = "abcdefghijklmnopqrstuvwxyz"

# Hebrew letters on hand-he.jpg: (letter, x0, y0, x1, y1), rough boxes in page pixels, row by row.
# Read off a grid by hand; glyphs_from_seeds snaps each to the ink actually there.
HEBREW_CURSIVE = [
    [("א", 795, 155, 838, 195), ("ב", 708, 155, 748, 192), ("ג", 622, 152, 670, 218), ("ד", 568, 160, 605, 195),
     ("ה", 475, 170, 525, 200), ("ו", 438, 174, 458, 196), ("ז", 372, 180, 416, 232), ("ח", 315, 180, 345, 205),
     ("ט", 262, 158, 308, 210), ("י", 197, 186, 212, 202), ("כ", 135, 190, 160, 210)],
    [("ל", 798, 212, 852, 262), ("מ", 712, 240, 742, 270), ("נ", 628, 245, 670, 300), ("ס", 580, 240, 620, 278),
     ("ע", 498, 240, 545, 302), ("פ", 432, 245, 468, 282), ("צ", 370, 235, 428, 300), ("ק", 305, 260, 345, 315),
     ("ר", 245, 262, 285, 290), ("ש", 195, 258, 235, 290), ("ת", 113, 262, 175, 315)],
    [("ף", 788, 270, 852, 342), ("ץ", 695, 268, 770, 350), ("ן", 635, 318, 660, 362), ("ם", 578, 322, 622, 355)],
]
HEBREW_FORMAL = [
    [("א", 785, 378, 840, 422), ("ב", 688, 384, 762, 430), ("ג", 620, 392, 666, 428), ("ד", 538, 396, 604, 430),
     ("ה", 462, 400, 508, 433), ("ו", 436, 404, 456, 428), ("ז", 368, 400, 402, 434), ("ח", 308, 402, 360, 436),
     ("ט", 224, 400, 280, 436), ("י", 174, 400, 196, 426)],
    [("כ", 786, 464, 828, 514), ("ל", 710, 446, 766, 506), ("מ", 616, 466, 676, 506), ("נ", 536, 474, 588, 511),
     ("ס", 478, 476, 522, 514), ("ע", 421, 470, 462, 514), ("פ", 346, 471, 406, 512), ("צ", 284, 471, 326, 518),
     ("ק", 236, 471, 276, 528), ("ר", 186, 476, 222, 508), ("ש", 141, 474, 182, 512), ("ת", 70, 476, 126, 516)],
    [("ף", 784, 541, 828, 602), ("ץ", 714, 551, 756, 604), ("ם", 648, 551, 696, 588), ("ן", 608, 554, 636, 606)],
]


class Letter:
    """One letter's clean mask, where it sat on the page, and its row's baseline there."""

    def __init__(self, char: str, mask: np.ndarray, x0: int, y0: int):
        ys, xs = np.nonzero(mask)
        if len(xs) == 0:
            raise ValueError(f"{char!r}: no ink found in its box")
        self.char = char
        self.mask = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
        self.left = x0 + xs.min()
        self.top = y0 + ys.min()
        self.bottom = y0 + ys.max()
        self.baseline = float(self.bottom)
        self.size = 1.0  # extra scaling for a letter drawn out of proportion with the rest

    @property
    def centre_x(self) -> float:
        return self.left + self.mask.shape[1] / 2


def fit_baselines(rows: list[list[Letter]], on_line: str = "") -> None:
    """
    Each row's baseline: a straight line through the letters' bottoms, ignoring letters that dip.
    A row made mostly of letters that dip (the final letters) can't find its own line that way;
    there the letters in `on_line` (which sit on the line) set the height and the row above sets the slant.
    """
    slope = 0.0
    for row in rows:
        refs = [l for l in row if l.char in on_line]
        if len(row) <= 6 and refs:
            ref = refs[0]
            offset = ref.bottom - slope * ref.centre_x
        else:
            xs = np.array([l.centre_x for l in row])
            ys = np.array([l.bottom for l in row], float)
            keep = np.ones(len(row), bool)
            for _ in range(3):
                slope, offset = np.polyfit(xs[keep], ys[keep], 1)
                keep = ys - (slope * xs + offset) < 5  # letters reaching well below the line dip
        for l in row:
            l.baseline = slope * l.centre_x + offset


def sit_on_line(rows: list[list[Letter]], chars: set[str]) -> None:
    """Stand these letters on the baseline: their lowest point becomes the line."""
    for row in rows:
        for l in row:
            if l.char in chars:
                l.baseline = float(l.bottom)


def stroke_width(mask: np.ndarray) -> float:
    dist = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 3)
    ridge = dist[dist >= np.percentile(dist[dist > 0], 70)]
    return float(np.median(ridge) * 2)


def outlines(mask: np.ndarray) -> list[tuple[np.ndarray, bool]]:
    """Smooth closed outlines of a mask, in enlarged pixel units: (points, is_hole)."""
    pad = 4
    big = cv2.resize(np.pad(mask.astype(np.float32), pad), None, fx=UP, fy=UP, interpolation=cv2.INTER_LINEAR)
    big = cv2.GaussianBlur(big, (0, 0), UP * 0.55)
    binary = (big > 0.42).astype(np.uint8)  # a touch under half, so one-pixel joins survive the smoothing
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    shapes = []
    for i, c in enumerate(contours):
        if cv2.contourArea(c) < (UP * 1.2) ** 2:
            continue
        pts = c[:, 0, :].astype(np.float32) - pad * UP
        simplified = cv2.approxPolyDP(pts.reshape(-1, 1, 2), UP * 0.18, True)[:, 0, :]
        if len(simplified) >= 3:
            is_hole = hierarchy[0][i][3] != -1  # it has a parent: the inside of a loop
            shapes.append((simplified, is_hole))
    return shapes


def draw_glyph(letter: Letter, scale: float, lsb: int, rsb: int, marks=()):
    """TrueType glyph + advance width. Outlines are smooth quadratic curves through the traced points.
    `marks`: extra pen marks (ellipses, font units) drawn with the letter, such as an accent."""
    scale *= letter.size
    pen = TTGlyphPen(None)
    for part in marks:
        pen_mark(pen, *part)
    h, w = letter.mask.shape
    for shape, is_hole in outlines(letter.mask):
        pts = [((x / UP) * scale + lsb, (letter.baseline - (letter.top + y / UP)) * scale) for x, y in shape]
        area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
        # TrueType: outlines clockwise, the insides of loops anticlockwise — or the loop fills in
        if (area > 0) != is_hole:
            pts.reverse()
        pts = [(round(x), round(y)) for x, y in pts]
        pen.qCurveTo(*pts, None)
        pen.closePath()
    return pen.glyph(), round(w * scale + lsb + rsb)


def pen_mark(pen, cx: float, cy: float, rx: float, ry: float, ang: float) -> None:
    """One mark of the pen: an ellipse (centre, half-length, half-width, angle°) in font units."""
    a = np.radians(ang)
    pts = []
    for t in np.linspace(0, 2 * np.pi, 12, endpoint=False)[::-1]:  # clockwise
        x, y = rx * np.cos(t), ry * np.sin(t)
        pts.append((round(cx + x * np.cos(a) - y * np.sin(a)), round(cy + x * np.sin(a) + y * np.cos(a))))
    pen.qCurveTo(*pts, None)
    pen.closePath()


def blob_glyph(parts: list[tuple[float, float, float, float, float]], advance: int):
    """Punctuation from the pen's own size: each part is an ellipse (cx, cy, rx, ry, angle°) in font units."""
    pen = TTGlyphPen(None)
    for part in parts:
        pen_mark(pen, *part)
    return pen.glyph(), advance


def punctuation(pen_w: float) -> dict[str, tuple]:
    """Simple marks drawn at the measured pen width (font units)."""
    r = pen_w * 0.62
    return {
        ".": blob_glyph([(r * 2, r, r * 1.05, r, 0)], round(r * 5)),
        ",": blob_glyph([(r * 2, r, r, r, 0), (r * 1.6, -r * 1.4, r * 0.5, r * 1.6, -25)], round(r * 5)),
        "'": blob_glyph([(r * 2, 620, r * 0.55, r * 1.7, -15)], round(r * 4.5)),
        "’": blob_glyph([(r * 2, 620, r * 0.55, r * 1.7, -15)], round(r * 4.5)),
        ":": blob_glyph([(r * 2, r, r, r, 0), (r * 2, 330, r, r, 0)], round(r * 5)),
        ";": blob_glyph([(r * 2, 330, r, r, 0), (r * 2, r, r, r, 0), (r * 1.6, -r * 1.4, r * 0.5, r * 1.6, -25)], round(r * 5)),
        "-": blob_glyph([(170, 260, 120, r * 0.55, 4)], 340),
        "–": blob_glyph([(230, 260, 190, r * 0.55, 3)], 460),
        "—": blob_glyph([(330, 260, 290, r * 0.55, 2)], 660),
        "·": blob_glyph([(r * 2.2, 280, r, r, 0)], round(r * 4.4)),
        "/": blob_glyph([(170, 300, 300, r * 0.55, 66)], 340),
    }


# Accented letters are his own letter with the accent drawn above it at his pen width, so a name like
# Clément stays in his hand instead of falling back to another font for one letter. (Not î ï: his i
# has its own dot, so they would need the stem alone.)
ACCENTED = {
    "é": ("e", "acute"), "è": ("e", "grave"), "ê": ("e", "circumflex"), "ë": ("e", "diaeresis"),
    "à": ("a", "grave"), "â": ("a", "circumflex"), "ä": ("a", "diaeresis"),
    "ô": ("o", "circumflex"), "ö": ("o", "diaeresis"),
    "ù": ("u", "grave"), "û": ("u", "circumflex"), "ü": ("u", "diaeresis"),
}


def accent_marks(kind: str, cx: float, top: float, pen_w: float) -> list[tuple]:
    """The accent's pen marks, centred at cx, a short gap above the letter's top, as thick as his pen."""
    r = pen_w * 0.62  # half the pen's width: the same size as the punctuation's dots
    base = top + pen_w * 0.9
    stroke = pen_w * 1.55  # half-length of an accent stroke
    if kind == "acute":
        return [(cx + stroke * 0.3, base + stroke * 0.8, stroke, r, 58)]
    if kind == "grave":
        return [(cx - stroke * 0.3, base + stroke * 0.8, stroke, r, -58)]
    if kind == "circumflex":
        return [(cx - stroke * 0.55, base + stroke * 0.6, stroke * 0.8, r, 48),
                (cx + stroke * 0.55, base + stroke * 0.6, stroke * 0.8, r, -48)]
    return [(cx - r * 2.1, base + r, r, r, 0), (cx + r * 2.1, base + r, r, r, 0)]  # diaeresis


def accented_glyphs(letters: dict[str, "Letter"], scale: float, side: int, pen_w: float) -> dict[str, tuple]:
    out = {}
    for char, (base, kind) in ACCENTED.items():
        if base not in letters:  # not this font's script (the Hebrew fonts)
            continue
        letter = letters[base]
        s = scale * letter.size
        width = letter.mask.shape[1] * s
        top = (letter.baseline - letter.top) * s
        out[char] = draw_glyph(letter, scale, side, side, accent_marks(kind, side + width / 2, top, pen_w))
    return out


def build(family: str, style: str, out_name: str, glyphs: dict[str, tuple], space: int) -> None:
    names = [".notdef", "space"]
    cmap = {32: "space"}
    outlines_by_name = {}
    metrics = {".notdef": (500, 0), "space": (space, 0)}
    empty = TTGlyphPen(None).glyph()
    outlines_by_name[".notdef"] = empty
    outlines_by_name["space"] = empty
    for char, (glyph, advance) in glyphs.items():
        name = f"uni{ord(char):04X}"
        names.append(name)
        cmap[ord(char)] = name
        outlines_by_name[name] = glyph
        metrics[name] = (advance, 0)

    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(outlines_by_name)
    for name, glyph in outlines_by_name.items():
        glyph.recalcBounds(fb.font["glyf"])
        metrics[name] = (metrics[name][0], getattr(glyph, "xMin", 0) or 0)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=950, descent=-350)
    fb.setupNameTable({"familyName": family, "styleName": style})
    fb.setupOS2(sTypoAscender=950, sTypoDescender=-350, sTypoLineGap=0, usWinAscent=1050, usWinDescent=420, achVendID="NIVS")
    fb.setupPost()
    fb.setupHead(unitsPerEm=1000, created=timestampNow(), modified=timestampNow())
    OUT.mkdir(parents=True, exist_ok=True)
    fb.font.flavor = "woff2"
    fb.save(OUT / out_name)
    print(f"  {out_name}: {len(glyphs)} glyphs")


def letters_from_boxes(ink, darkest, region, rows, font: str) -> list[list[Letter]]:
    seeds = [(x0, y0, x1, y1) for row in rows for _, x0, y0, x1, y1 in row]
    boxes = iter(glyphs_from_seeds(ink, region, seeds))
    out = []
    for row in rows:
        letters = []
        for char, *_ in row:
            box = next(boxes)
            mask, mx, my = glyph_mask(ink, darkest, box, pad=3, bridge=char not in APART, close=char in CLOSE[font])
            letters.append(Letter(char, mask, mx, my))
        out.append(letters)
    return out


def check_sheet(rows: list[list[Letter]], out: Path) -> None:
    """Every letter as traced, with its fitted baseline in red — to check shapes and placement."""
    tiles = []
    for row in rows:
        for l in row:
            h, w = l.mask.shape
            above = int(l.baseline - l.top) + 4
            canvas = np.full((90, w + 10, 3), 255, np.uint8)
            y_off = 60 - above
            ys, xs = np.nonzero(l.mask)
            ok = (ys + y_off >= 0) & (ys + y_off < 90)
            canvas[ys[ok] + y_off, xs[ok] + 5] = 0
            canvas[60, :] = (0, 0, 255)
            tile = cv2.resize(canvas, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
            tile[:22, :] = 255
            from PIL import Image, ImageDraw, ImageFont  # only for the check sheet's labels

            img = Image.fromarray(tile)
            ImageDraw.Draw(img).text((4, 0), l.char, fill=(0, 120, 0), font=ImageFont.truetype("arial.ttf", 18))
            tiles.append(np.array(img))
    width = 1400
    lines, cur, used = [], [], 0
    for t in tiles:
        if used + t.shape[1] > width and cur:
            lines.append(np.hstack(cur + [np.full((180, width - used, 3), 255, np.uint8)]))
            cur, used = [], 0
        cur.append(t)
        used += t.shape[1]
    lines.append(np.hstack(cur + [np.full((180, width - used, 3), 255, np.uint8)]))
    cv2.imwrite(str(out), np.vstack(lines))


def extras() -> tuple[list[tuple["Letter", float]], dict[str, "Letter"]]:
    """
    The extras page: digits and symbols for the English font (each with its own scale, since this photo
    was taken from a different distance), and the two ך for the Hebrew fonts.
    On paper the digits stand as tall as capitals, so they set the scale (700 font units); they are
    then drawn at DIGIT_HEIGHT.
    """
    ink, darkest = ink_of(SOURCES / "hand-extra.jpg", cv2.ROTATE_90_COUNTERCLOCKWISE)
    boxes = [b for b in find_glyphs(ink, (300, 200, 1712, 830), [340, 490, 650], rtl=False, gap=14) if (b.x1 - b.x0) * (b.y1 - b.y0) >= 300]
    rows: list[list[Letter]] = []
    for r, names in enumerate(EXTRA_ROWS):
        row_boxes = [b for b in boxes if b.row == r]
        if len(row_boxes) != len(names):
            raise SystemExit(f"extras row {r}: found {len(row_boxes)} marks, expected {len(names)}")
        letters = []
        for name, box in zip(names, row_boxes):
            if name is None:
                continue
            if name == "→":
                # its shaft is drawn lightly and separately, left of the head: widen the box to take it in
                box = Glyph(box.x0 - 70, box.y0, box.x1, box.y1, box.row)
            mask, mx, my = glyph_mask(ink, darkest, box, pad=4, bridge=name not in APART, floor=FULL_WEIGHT.get(name, 0.75))
            letters.append(Letter(name, mask, mx, my))
        rows.append(letters)

    # Height on the line: the digits fit their own baseline; on the symbol row ? ! @ & stand on the line.
    fit_baselines(rows[:1])
    on = [l for l in rows[1] if l.char in "?!@&"]
    slope, offset = np.polyfit([l.centre_x for l in on], [l.bottom for l in on], 1)
    for l in rows[1]:
        l.baseline = slope * l.centre_x + offset
    scale = 700 / float(np.median([d.baseline - d.top for d in rows[0]]))

    # The arrow and bracket row has nothing standing on the line, so place it the way type does:
    # brackets and braces centred on his parentheses, arrows at the middle of his small letters.
    parens = [l for l in rows[1] if l.char in "()"]
    paren_mid = np.mean([(l.baseline - (l.top + l.bottom) / 2) for l in parens]) * scale
    for l in rows[2]:
        mid_font = 160.0 if l.char in "→←" else paren_mid
        l.baseline = (l.top + l.bottom) / 2 + mid_font / scale

    # Digits stand a little shorter than capitals, so a number in running text doesn't loom over it.
    digit_scale = scale * DIGIT_HEIGHT / 700
    latin = [(l, digit_scale) for l in rows[0]] + [(l, scale) for row in rows[1:3] for l in row]
    kafs = {l.char.split(":")[1]: l for l in rows[3]}
    return latin, kafs


def seat_final_kaf(kaf: "Letter", rows: list[list["Letter"]], scale: float) -> float:
    """
    Fit Niv's ך to the Hebrew font it joins: its top level with ד's top, its stem as deep as ן's.
    Returns the scale to draw it at (its own row has no letters standing on the line to measure).
    """
    dalet = next(l for row in rows for l in row if l.char == "ד")
    nun = next(l for row in rows for l in row if l.char == "ן")
    top = (dalet.baseline - dalet.top) * scale
    depth = (nun.bottom - nun.baseline) * scale
    kaf_scale = (top + depth) / (kaf.bottom - kaf.top)
    kaf.baseline = kaf.top + top / kaf_scale
    kaf.char = "ך"
    return kaf_scale


# Sizes (font units, 1000 = the font size): English capitals 700. On paper Niv's Hebrew is about
# 60% the height of his English capitals and his English small letters 44%; Hebrew is set a little
# larger than that so it reads at the same weight as English beside it.
def make_font(rows: list[list[Letter]], height_rows: list[int], target: int, family: str, style: str, out_name: str, extra: list | None = None):
    if CHECK_DIR:
        check_sheet(rows, CHECK_DIR / out_name.replace(".woff2", ".png"))
    all_letters = [l for row in rows for l in row]
    heights = [l.baseline - l.top for i in height_rows for l in rows[i]]
    scale = target / float(np.median(heights))
    pen_w = float(np.median([stroke_width(l.mask) for l in all_letters])) * scale
    side = round(pen_w * 0.85)  # space either side of a letter, from the pen's own width
    glyphs = {l.char: draw_glyph(l, scale, side, side) for l in all_letters}
    for letter, own_scale in extra or []:
        glyphs[letter.char] = draw_glyph(letter, own_scale(scale) if callable(own_scale) else own_scale, side, side)
    glyphs.update(punctuation(pen_w))
    glyphs.update(accented_glyphs({l.char: l for l in all_letters}, scale, side, pen_w))
    build(family, style, out_name, glyphs, space=round(target * 0.42))
    return scale


def main() -> None:
    en_ink, en_dark = ink_of(SOURCES / "hand-en.jpg")
    boxes = [
        b for b in find_glyphs(en_ink, (90, 115, 800, 580), [200, 272, 345, 422, 500], rtl=False)
        if not any(x0 <= (b.x0 + b.x1) / 2 <= x1 and y0 <= (b.y0 + b.y1) / 2 <= y1 for x0, y0, x1, y1 in EN_SKIP)
    ]
    expected = LATIN_UPPER + LATIN_LOWER
    if len(boxes) != len(expected):
        raise SystemExit(f"English: found {len(boxes)} letters, expected {len(expected)}")
    rows: list[list[Letter]] = [[] for _ in range(6)]
    for char, box in zip(expected, boxes):
        mask, mx, my = glyph_mask(en_ink, en_dark, box, bridge=char not in APART, close=char in CLOSE["latin"])
        rows[box.row].append(Letter(char, mask, mx, my))
    extra_latin, kafs = extras()
    print("[1/3] English")
    fit_baselines(rows)
    sit_on_line(rows, SIT_ON_LINE["latin"])
    make_font(rows, [0, 1, 2], 700, "Niv Hand", "Regular", "niv-hand-latin.woff2", extra_latin)

    he_ink, he_dark = ink_of(SOURCES / "hand-he.jpg")
    for i, (table, style, out_name, target) in enumerate(
        [(HEBREW_FORMAL, "Regular", "niv-hand-hebrew.woff2", 470), (HEBREW_CURSIVE, "Regular", "niv-hand-hebrew-cursive.woff2", 440)], 2
    ):
        print(f"[{i}/3] Hebrew {'print' if table is HEBREW_FORMAL else 'cursive'}")
        font = "print" if table is HEBREW_FORMAL else "cursive"
        rows = letters_from_boxes(he_ink, he_dark, (40, 140, 885, 625), table, font)
        fit_baselines(rows, on_line="ם")
        sit_on_line(rows, SIT_ON_LINE[font])
        letters = {l.char: l for row in rows for l in row}
        for char, model in SAME_HEIGHT_AS[font].items():
            letters[char].size = (letters[model].baseline - letters[model].top) / (letters[char].baseline - letters[char].top)
        family = "Niv Hand" if table is HEBREW_FORMAL else "Niv Hand Cursive"
        kaf = kafs["print" if table is HEBREW_FORMAL else "cursive"]
        # ך's scale depends on the font's own scale, known only inside make_font
        make_font(rows, [0, 1], target, family, style, out_name, [(kaf, lambda s, k=kaf, r=rows: seat_final_kaf(k, r, s))])


if __name__ == "__main__":
    main()
