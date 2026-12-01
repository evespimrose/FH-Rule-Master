# -*- coding: utf-8 -*-
"""룰북 Quick Guide 쪽의 아이콘 목록을 읽고, 본문 쪽에서 같은 아이콘이 쓰인 곳을 찾음.

아이콘은 모두 벡터 경로임. 목록의 아이콘마다 경로(도형 종류 순서, 좌표)를 기억해 두고, 본문 쪽 도형 가운데
같은 경로를 크기만 바꿔 쓴 것을 그 아이콘으로 인정함. 그림 자국만 닮은 이미지는 아이콘으로 보지 않음.
"""
import re
from collections import defaultdict
from dataclasses import dataclass

import pymupdf
from pdf_geometry import cluster

LEGEND_HEADINGS = ("General Icons", "Conditions and Effects", "Equip Slots")
HEADING_FONT, HEADING_MIN_SIZE = "Pirata", 12
# 목록의 아이콘은 쪽 왼쪽에 있음. 오른쪽은 Scenario Level 표와 Monster Key 임
LEGEND_LEFT = 0.74
ICON_MIN, ICON_MAX = 8, 60
PART_MAX = 120
SHAPE_MIN = 0.5
GROUP_GAP = 2
LABEL_REACH, LABEL_COLUMN, LABEL_SLACK = 36, 28, 2
HEADING_ROW_TOL = 5
ROW_GAP = 15
OCCURRENCE_MIN = 5
PATH_TOL, PATH_TOL_REL, SCALE_TOL = 0.05, 0.01, 0.04
REF = re.compile(r"\(?pp?\.\s*[\d,–-]+\)?")


@dataclass
class Shape:
    kinds: str
    pts: list
    bb: tuple
    fill: tuple | None
    vis: pymupdf.Rect


@dataclass
class LegendIcon:
    id: int
    label: str
    refs: list
    section: str
    rect: pymupdf.Rect
    members: list
    anchor: Shape

    @property
    def token(self):
        return re.sub(r"[^a-z0-9]+", "-", self.label.lower()).strip("-")


@dataclass
class Occurrence:
    icon: LegendIcon
    rect: pymupdf.Rect
    scale: float
    used: list
    color_gap: float


def item_points(item):
    op = item[0]
    if op == "l":
        return [item[1], item[2]]
    if op == "c":
        return list(item[1:5])
    if op == "re":
        r = item[1]
        return [r.tl, r.tr, r.br, r.bl]
    if op == "qu":
        q = item[1]
        return [q.ul, q.ur, q.lr, q.ll]
    return []


def page_shapes(drawings):
    out = []
    for d, vis in drawings:
        pts = [(p.x, p.y) for item in d["items"] for p in item_points(item)]
        if pts:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            out.append(Shape("".join(item[0] for item in d["items"]), pts,
                             (min(xs), min(ys), max(xs), max(ys)), d.get("fill"), pymupdf.Rect(vis)))
    return out


def find_legend_page(doc):
    for pno, page in enumerate(doc):
        text = page.get_text()
        if all(h in text for h in LEGEND_HEADINGS):
            return pno
    raise RuntimeError("룰북에서 Quick Guide 아이콘 목록 쪽을 못 찾음")


def page_spans(page):
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            yield from ln["spans"]


def label_spans(page):
    headings, labels = [], []
    for sp in page_spans(page):
        if sp["text"].strip():
            is_heading = HEADING_FONT in sp["font"] and sp["size"] >= HEADING_MIN_SIZE
            (headings if is_heading else labels).append((pymupdf.Rect(sp["bbox"]), sp["text"].strip()))
    return headings, labels


def icon_groups(shapes, zone):
    parts = [s for s in shapes if SHAPE_MIN < max(s.vis.width, s.vis.height) < PART_MAX]
    groups = []
    for grp in cluster([tuple(s.vis) for s in parts], gap=GROUP_GAP):
        members = [parts[i] for i in grp]
        rect = pymupdf.Rect(members[0].vis)
        for m in members[1:]:
            rect |= m.vis
        if ICON_MIN <= rect.width <= ICON_MAX and ICON_MIN <= rect.height <= ICON_MAX and zone.contains(rect):
            groups.append((rect, members))
    return groups


def row_major(groups):
    # 같은 줄의 아이콘은 아래 끝이 거의 같음. 아래 끝으로 줄을 나눈 뒤 줄 안에서 왼쪽부터 셈
    ordered = sorted(groups, key=lambda g: g[0].y1)
    rows, last = [], None
    for g in ordered:
        if last is None or g[0].y1 - last > ROW_GAP:
            rows.append([])
        rows[-1].append(g)
        last = g[0].y1
    return [g for row in rows for g in sorted(row, key=lambda g: g[0].x0)]


def column_owner(span_rect, groups):
    cx = (span_rect.x0 + span_rect.x1) / 2
    best, best_dx = None, LABEL_COLUMN + 1
    for rect, _ in groups:
        dx = abs(cx - (rect.x0 + rect.x1) / 2)
        if rect.y1 - LABEL_SLACK <= span_rect.y0 <= rect.y1 + LABEL_REACH and dx < best_dx:
            best, best_dx = rect, dx
    return best


def assign_labels(labels, groups):
    spans = defaultdict(list)
    for rect, text in labels:
        owner = column_owner(rect, groups)
        if owner is not None:
            spans[tuple(owner)].append((round(rect.y0), rect.x0, text))
    return spans


def section_of(rect, headings, page_width):
    above = [(r, t) for r, t in headings if r.y0 <= rect.y0 and r.x0 < page_width * LEGEND_LEFT]
    top = max(r.y0 for r, _ in above)
    return min((h for h in above if h[0].y0 >= top - HEADING_ROW_TOL), key=lambda h: h[0].x0)[1]


def read_legend(page, drawings):
    headings, labels = label_spans(page)
    if not headings:
        raise RuntimeError("Quick Guide 쪽에서 구역 제목 글자를 못 찾음")
    zone = pymupdf.Rect(0, min(r.y0 for r, _ in headings), page.rect.width * LEGEND_LEFT,
                        next((r.y0 for r, t in headings if t == "Cards"), page.rect.height))
    groups = icon_groups(page_shapes(drawings), zone)
    spans = assign_labels(labels, groups)
    icons = []
    for rect, members in row_major(groups):
        texts = [t for _, _, t in sorted(spans[tuple(rect)])]
        label = " ".join(t for t in texts if not REF.fullmatch(t)).strip()
        if label:
            anchor = max(members, key=lambda m: (len(m.pts), (m.bb[2] - m.bb[0]) * (m.bb[3] - m.bb[1])))
            icons.append(LegendIcon(len(icons), re.sub(r"\s+", " ", label), [t for t in texts if REF.fullmatch(t)],
                                    section_of(rect, headings, page.rect.width), rect, members, anchor))
    if not icons:
        raise RuntimeError("Quick Guide 쪽에서 이름이 붙은 아이콘을 못 찾음")
    return icons


def fits(m, b, scale, tx, ty, tol):
    if m.kinds != b.kinds:
        return False
    return all(abs(mx * scale + tx - bx) <= tol and abs(my * scale + ty - by) <= tol
               for (mx, my), (bx, by) in zip(m.pts, b.pts))


def color_gap(members, used):
    gap = 0.0
    for m, u in zip(members, used):
        if m.fill is None or u.fill is None:
            gap += 0.0 if m.fill is u.fill else 1.0
        else:
            gap += sum(abs(a - b) for a, b in zip(m.fill, u.fill))
    return gap


def anchor_scale(icon, b):
    am, bb = icon.anchor.bb, b.bb
    aw, ah, bw, bh = am[2] - am[0], am[3] - am[1], bb[2] - bb[0], bb[3] - bb[1]
    if min(bw, bh) < OCCURRENCE_MIN or min(aw, ah) < SHAPE_MIN:
        return None
    scale = bw / aw
    return scale if abs(bh / ah - scale) <= SCALE_TOL * scale else None


def place_icon(icon, rest, b, by_kind):
    scale = anchor_scale(icon, b)
    if scale is None:
        return None
    am = icon.anchor.bb
    tx, ty = b.bb[0] - am[0] * scale, b.bb[1] - am[1] * scale
    tol = max(PATH_TOL, PATH_TOL_REL * (b.bb[2] - b.bb[0]))
    if not fits(icon.anchor, b, scale, tx, ty, tol):
        return None
    used = [b]
    for m in rest:
        hit = next((x for x in by_kind.get(m.kinds, []) if fits(m, x, scale, tx, ty, tol)), None)
        if hit is None:
            return None
        used.append(hit)
    rect = pymupdf.Rect(used[0].vis)
    for u in used[1:]:
        rect |= u.vis
    return Occurrence(icon, rect, scale, used, color_gap([icon.anchor] + rest, used))


def match_icon(icon, by_kind):
    rest = [m for m in icon.members if m is not icon.anchor]
    placed = (place_icon(icon, rest, b, by_kind) for b in by_kind.get(icon.anchor.kinds, []))
    return [o for o in placed if o is not None]


def find_occurrences(drawings, legend):
    by_kind = defaultdict(list)
    for s in page_shapes(drawings):
        by_kind[s.kinds].append(s)
    cands = [o for icon in legend for o in match_icon(icon, by_kind)]
    # 같은 도형을 둘 이상의 아이콘이 요구하면 멤버가 많은 쪽, 그다음 색이 가까운 쪽을 택함
    cands.sort(key=lambda o: (-len(o.used), -sum(len(u.pts) for u in o.used), o.color_gap))
    claimed, out = set(), []
    for o in cands:
        ids = {id(u) for u in o.used}
        if not ids & claimed:
            claimed |= ids
            out.append(o)
    return out
