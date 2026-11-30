# -*- coding: utf-8 -*-
"""글룸헤이븐/프로스트헤이븐 규칙 원문을 codegraph docs 용 원자 노트 그래프로 분해함.

사용법: python scripts/build_fh_doc_graph.py [--survey] [--out <폴더>]
입력: raw/ 의 PDF 4종(GH 룰북, 미니어처 라벨, 몬스터 AI, 1인용 시나리오)과 FAQ 마크다운 2종
산출: --out 폴더(기본 wiki/)의 gh/, labels/, ai/, solo/, fhf/, g2f/, marks/, README.md, .codegraphignore
      위 일곱 하위 폴더는 돌릴 때마다 지우고 다시 만듦. 손으로 고친 노트가 있는 폴더를 --out 으로 주면 사라짐

원문 글자와 그림·마크를 모두 담아 PDF 없이 읽히게 함. 원자 종류는 문단(P), 표 행(T), 그림(F),
항목(I), 질의응답(Q), 정답(A), 해설(E), 마크(M) 임. 마크(상태·원소 아이콘)는 같은 모양이 여러 쪽에
반복돼도 해시별로 PNG 한 장과 노트 하나로 묶고 본문 원자가 링크함.

--survey 를 주면 좌측 여백 마크의 고유 해시와 등장 문맥을 _survey/icons.md 에 적어 줌. 그 목록을 보고
아래 ICON_NAMES 를 채우면 마크 노트가 뜻있는 이름을 갖음. 채우지 않으면 ICON-<해시16> 로 둠.
"""
import argparse
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
OUT = ROOT / "wiki"
SURVEY = ROOT / "_survey"
TODAY = "2026-11-03"

GH_PDF = RAW / "GH-Rule-Book.pdf"
LBL_PDF = RAW / "Gloomhaven_MiniatureBaseLabels_Summons-and-Characters_EN.pdf"
AI_PDF = RAW / "Gloomhaven_Monster_AI_KR_ver2.pdf"
SOLO_PDF = RAW / "글룸헤이븐_1인용_시나리오책자.pdf"
FH_FAQ = RAW / "frosthaven-faq.md"
GH2_FAQ = RAW / "gloomhaven2e-faq.md"

FH_URL = "https://cephalofairgames.github.io/frosthaven-faq/"
GH2_URL = "https://cephalofairgames.github.io/gloomhaven2e-faq/"

GH_DOC = "Gloomhaven Rule Book (Gloomhaven Second Edition)"
LBL_DOC = "Gloomhaven Miniature Base Labels: Summons and Characters"
AI_DOC = "Gloomhaven Monster AI (한국어 ver2)"
SOLO_DOC = "글룸헤이븐 1인용 시나리오책자"
FH_DOC = "Official FAQ for Frosthaven"
GH2_DOC = "Official FAQ for Gloomhaven (2025) or Second Edition"

KIND_NAME = {"P": "문단", "T": "표 행", "F": "그림", "I": "항목",
             "Q": "질의응답", "A": "정답", "E": "해설", "M": "마크"}

# 좌측 여백 마크와 그림의 크기 기준(px). 룰북 쪽 폭에 맞춰 조절함
GH_LEFT = 0.42
ICON_MIN, ICON_MAX = 28, 78
FIG_MIN_W, FIG_MIN_H = 70, 50
# 이 비율을 가로·세로 모두 넘는 그림은 쪽 바탕(배경)으로 봄. 그림이 아니라 바탕이므로 그림 후보에서 뺌
FULL_PAGE = 0.9

# 마크 해시 -> 영어 이름. --survey 로 낸 _survey/icons.md 를 보고 채움. 그림과 문맥으로 확인한 마크만 두고
# 나머지(사진, 배경 조각)는 ICON-<해시16> 로 둠
ICON_NAMES = {
    "fff783c183c1c3cf": "six-elements",
    "3c243c3c567e7e24": "body-slot",
    "007e7e66647a7600": "rolling-modifier",
    "007e7e7e687a7e00": "shuffle-symbol",
    "01367c685e2e3820": "attack",
    "3866daa5a55a6618": "target",
    "00183c42423c1800": "poison",
    "00183c6e463c1800": "pierce",
    "00183c6e4e3c1800": "push",
    "00183c7a723c1800": "pull",
    "00183c7e7e3c1800": "add-target",
    "1d1e3c666e3c1800": "immobilize",
    "3838246666341800": "wound",
    "0010707e7e020000": "any-element",
    "00c2e0e0e0e0c200": "earth-light-dark",
    "0253d20505434300": "fire-ice-air",
    "003c7e7e7e7e7e00": "shield",
    "3400287efe7e0000": "character-tokens",
    "00083cfcbc3c0000": "summons-tracker",
    "00183c7c3c3c0000": "enhancement-plus-one",
    "00003c3d3c3c0000": "enhancement-plus-one",
    "007e7e3e1e7e7e00": "qr-code",
}


# ---------- 공통 도구 ----------

def clean(s):
    s = s.replace("\xa0", " ").replace("\u2003", " ").replace("\u2002", " ")
    s = s.replace("\u200b", "").replace("\ufeff", "")
    return re.sub(r"[ \t]+", " ", s).strip()


def join_lines(text):
    out = ""
    for ln in (clean(x) for x in text.split("\n")):
        if not ln:
            continue
        if not out:
            out = ln
        elif out.endswith("-"):
            out += ln
        else:
            out += " " + ln
    return out


def slug(s, limit=48):
    s = re.sub(r"[^0-9A-Za-z가-힣]+", "_", s).strip("_")
    # codegraph 는 이름에 credential, secret, private key 가 든 파일을 비밀정보로 보고 색인에서 뺌
    s = re.sub(r"credential", "cred", s, flags=re.I)
    s = re.sub(r"secret", "scrt", s, flags=re.I)
    s = re.sub(r"private_?key", "privkey", s, flags=re.I)
    return (s[:limit].rstrip("_") if len(s) > limit else s) or "x"


def safe_md(s):
    # 원문의 "](" 나 이중 대괄호가 링크로 읽혀 가짜 연결선이 생기지 않게 함
    return s.replace("](", "] (").replace("[[", "[ [").replace("]]", "] ]")


def yq(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def short(s, n=100):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def link(name):
    return f"[[{name}]]"


class Names:
    def __init__(self):
        self.used = set()

    def make(self, ident, text):
        base = f"{ident}_{slug(text)}" if text else ident
        name, k = base, 2
        while name.lower() in self.used:
            name, k = f"{base}_{k}", k + 1
        self.used.add(name.lower())
        return name


NAMES = Names()


def unique_id(base, used):
    ident, k = base, 2
    while ident in used:
        ident, k = f"{base}-{k}", k + 1
    used.add(ident)
    return ident


def write(path, front, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    head = "\n".join(f"{k}: {yq(v)}" for k, v in front.items())
    path.write_text(f"---\n{head}\n---\n{body.rstrip()}\n", encoding="utf-8")


def save_png(path, pix):
    path.parent.mkdir(parents=True, exist_ok=True)
    pix.save(path)


def page_lines(page, min_size=3.0):
    out = []
    for blk in page.get_text("dict")["blocks"]:
        if blk.get("type") != 0:
            continue
        for ln in blk["lines"]:
            spans = [s for s in ln["spans"] if s["text"].strip()]
            text = clean("".join(s["text"] for s in ln["spans"]))
            if not spans or not text or max(s["size"] for s in spans) < min_size:
                continue
            out.append({"x0": ln["bbox"][0], "y0": ln["bbox"][1], "x1": ln["bbox"][2], "y1": ln["bbox"][3],
                        "size": max(s["size"] for s in spans),
                        "bold": any(("Bold" in s["font"]) or (s["flags"] & 16) for s in spans),
                        "text": text})
    return out


def bold_blocks(page):
    out = {}
    for blk in page.get_text("dict")["blocks"]:
        if blk.get("type") != 0:
            continue
        spans = [s for ln in blk["lines"] for s in ln["spans"] if s["text"].strip()]
        if spans:
            out[blk["number"]] = all(("Bold" in s["font"]) or (s["flags"] & 16) for s in spans)
    return out


def cluster(rects, cell=4, gap=4):
    # 겹치거나 gap 안으로 붙은 사각형을 격자 칸으로 묶음. 쌍마다 비교하면 그림이 많은 쪽에서 너무 느림
    parent = list(range(len(rects)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner = {}
    for i, r in enumerate(rects):
        for cx in range(int((r[0] - gap) // cell), int((r[2] + gap) // cell) + 1):
            for cy in range(int((r[1] - gap) // cell), int((r[3] + gap) // cell) + 1):
                j = owner.setdefault((cx, cy), i)
                if j != i:
                    parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i in range(len(rects)):
        groups[find(i)].append(i)
    return list(groups.values())


def cluster_boxes(rects, gap=3):
    if not rects:
        return []
    groups = cluster([tuple(r) for r in rects], gap=gap)
    out = []
    for g in groups:
        out.append(pymupdf.Rect(min(rects[i][0] for i in g), min(rects[i][1] for i in g),
                                max(rects[i][2] for i in g), max(rects[i][3] for i in g)))
    return out


def visible_drawings(page):
    # 잘라내기 경로(clip) 안쪽만 보이므로 도형 좌표를 감싼 clip 영역과 교차시킴
    out, stack = [], []
    for d in page.get_drawings(extended=True):
        level = d.get("level", 0)
        while stack and stack[-1][0] >= level:
            stack.pop()
        if d["type"] == "clip":
            stack.append((level, pymupdf.Rect(d["scissor"])))
            continue
        if d["type"] == "group":
            continue
        r = list(d["rect"])
        for _, s in stack:
            r = [max(r[0], s.x0), max(r[1], s.y0), min(r[2], s.x1), min(r[3], s.y1)]
        # 지시선 같은 직선은 넓이가 0이라 Rect.is_empty 로 거르면 사라짐
        if r[0] <= r[2] and r[1] <= r[3]:
            out.append((d, r))
    return out


def table_rows(tab):
    rows = [[clean(c or "") for c in r] for r in tab.extract()]
    rows = [r for r in rows if any(r)]
    if not rows:
        return []
    head = rows[0]
    header = head if len([c for c in head if c]) >= 2 and len(rows) > 1 \
        and max((len(c) for c in head if c), default=0) <= 24 else None
    body = rows[1:] if header else rows
    names = list(header) if header else []
    for i in range(1, len(names)):
        names[i] = names[i] or names[i - 1]
    out = []
    for r in body:
        label = next((c for c in r if c), "")
        cols = names or [f"칸{i + 1}" for i in range(len(r))]
        pairs = [f"{h or '-'}: {v}" for h, v in zip(cols, r) if v]
        out.append({"label": label, "text": "; ".join(pairs)})
    return out


def figure_regions(page, header_y, footer_y, min_w=FIG_MIN_W, min_h=FIG_MIN_H, skip=()):
    # 큰 래스터 그림과 큰 도형만 모아 그림 영역으로 묶음. 작은 마크·타일은 크기로 걸러짐
    pr = page.rect
    max_w, max_h = pr.width * FULL_PAGE, pr.height * FULL_PAGE
    rects = []
    for info in page.get_image_info():
        # 쪽 바탕 그림은 쪽 밖으로 삐져나오기도 하므로 쪽 안으로 잘라 봄
        r = pymupdf.Rect(info["bbox"]) & pr
        if r.width >= min_w and r.height >= min_h and r.width < max_w and r.height < max_h \
                and r.y1 > header_y and r.y0 < footer_y:
            rects.append(r)
    for _, vis in visible_drawings(page):
        r = pymupdf.Rect(vis) & pr
        if min_w <= r.width < max_w and min_h <= r.height < max_h \
                and r.y1 > header_y and r.y0 < footer_y:
            rects.append(r)
    out = []
    for b in cluster_boxes(rects, gap=12):
        # 묶은 뒤에도 쪽 바탕 크기면 뺌. 안 그러면 그 안의 본문 글자와 마크가 통째로 빠짐
        if b.width < min_w or b.height < min_h or b.width >= max_w or b.height >= max_h:
            continue
        if any(sb.contains(b.tl + (1, 1)) for sb in skip):
            continue
        out.append(b)
    return out


# ---------- GH 룰북 ----------

def gh_outline(doc):
    toc = [(lvl, clean(t), pg) for lvl, t, pg in doc.get_toc()]
    hubs, used = [], set()
    for lvl, title, page in toc:
        if not title:
            continue
        m = re.match(r"^(\d+(?:\.\d+)*)\.?\s+(.*)$", title)
        if m:
            num, text = m.group(1), m.group(2).strip()
            ident = "GH-" + num.replace(".", "-")
        else:
            num, text = "", title
            ident = "GH-APX-" + slug(title, 28)
        while ident in used:
            ident += "b"
        used.add(ident)
        parent = next((h for h in reversed(hubs) if h["level"] < lvl), None)
        hub = {"id": ident, "num": num, "title": text, "level": lvl, "page": page, "parent": parent,
               "children": [], "atoms": [], "found": False, "y": 0.0}
        if parent:
            parent["children"].append(hub)
            hub["top"] = parent["top"]
        else:
            hub["top"] = hub
        hubs.append(hub)
    if not hubs:
        for p in range(len(doc)):
            hub = {"id": f"GH-P{p + 1:02d}", "num": "", "title": f"쪽 {p + 1}", "level": 1, "page": p + 1,
                   "parent": None, "children": [], "atoms": [], "found": True, "y": 0.0}
            hub["top"] = hub
            hubs.append(hub)
    return hubs


def gh_markers(doc, hubs):
    marks, missing = [], []
    for h in hubs:
        h["y"], h["found"] = 0.0, False
        if not h["num"]:
            marks.append({"hub": h, "page": h["page"] - 1, "y": 0.0})
            continue
        pat = re.compile(rf"^{re.escape(h['num'])}(?:\.|\s|$)")
        for pno in (h["page"] - 1, h["page"]):
            if pno < 0 or pno >= len(doc):
                break
            hit = [b for b in doc[pno].get_text("blocks")
                   if b[6] == 0 and b[0] < doc[pno].rect.width * GH_LEFT and pat.match(clean(b[4]))]
            if hit:
                h["page"], h["y"], h["found"] = pno + 1, hit[0][1], True
                break
        if not h["found"]:
            missing.append(h["id"])
        marks.append({"hub": h, "page": h["page"] - 1, "y": h["y"] if h["found"] else 0.0})
    marks.sort(key=lambda m: (m["page"], m["y"]))
    return marks, missing


def icon_hash(pix):
    # 회색조 8x8 평균 격자를 기준값과 견줘 64비트로 만듦. 같은 아이콘이 쪽마다 같은 해시를 갖게 함
    g = pymupdf.Pixmap(pymupdf.csGRAY, pix)
    w, h, stride, s = g.width, g.height, g.stride, g.samples
    n, cells = 8, []
    for cy in range(n):
        for cx in range(n):
            x0, x1 = cx * w // n, max(cx * w // n + 1, (cx + 1) * w // n)
            y0, y1 = cy * h // n, max(cy * h // n + 1, (cy + 1) * h // n)
            tot = cnt = 0
            for y in range(y0, y1):
                row = y * stride
                for x in range(x0, x1):
                    tot += s[row + x]
                    cnt += 1
            cells.append(tot // cnt if cnt else 255)
    avg = sum(cells) / len(cells)
    bits = 0
    for i, v in enumerate(cells):
        if v < avg - 6:
            bits |= 1 << i
    return f"{bits:016x}"


def gh_icon_boxes(page, header_y, footer_y):
    boxes = []

    def add(r):
        if ICON_MIN <= r.width <= ICON_MAX and ICON_MIN <= r.height <= ICON_MAX \
                and r.y1 > header_y and r.y0 < footer_y and 0.75 <= r.width / max(r.height, 1.0) <= 1.34:
            boxes.append(r)

    for info in page.get_image_info():
        add(pymupdf.Rect(info["bbox"]))
    for _, vis in visible_drawings(page):
        r = pymupdf.Rect(vis)
        if r.x0 < page.rect.width * 0.35:
            add(r)
    return cluster_boxes(boxes, gap=2)


# PDF 는 문장 속 아이콘 자리를 EM/EN 공백으로 비우고 그 위에 아이콘을 얹음. 콜아웃(네모 안 글자)의 글자는
# 별도 텍스트 블록이라 문단에서 떨어져 나오므로 제자리에 {글자} 로 되돌리고, 글자 없는 아이콘 자리는 {icon} 으로 남김
GAP_RUN = re.compile(r"[\N{EN SPACE}\N{EM SPACE}]+")
CALLOUT_TEXT = re.compile(r"[A-Za-z0-9](?: [A-Za-z0-9])*")
CALLOUT_MAX = 8
INLINE_ICON_MIN, INLINE_ICON_MAX = 5, 40
GAP_PAD = 4


def block_lines(boxes):
    for b in boxes:
        for li, ln in enumerate(b[4].split("\n")):
            yield b[5], li, ln


def line_gaps(ln, ws):
    # 낱말 수가 words 와 다르면 짝이 안 맞으므로 건너뜀
    toks = list(re.finditer(r"[^ ]+", ln))
    if len(ws) != len(toks):
        return []
    rects = []
    for m in GAP_RUN.finditer(ln):
        w = ws[next(i for i, t in enumerate(toks) if t.start() <= m.start() < t.end())]
        rects.append(pymupdf.Rect(w[0], w[1] - GAP_PAD, w[2], w[3] + GAP_PAD))
    return rects


def gap_rects(page, boxes):
    words = {}
    for w in page.get_text("words"):
        words.setdefault((w[5], w[6]), []).append(w)
    gaps = {}
    for bn, li, ln in block_lines(boxes):
        ws = sorted(words.get((bn, li), []), key=lambda w: w[7])
        for gi, rect in enumerate(line_gaps(ln, ws)):
            gaps[(bn, li, gi)] = rect
    return gaps


def gap_letters(boxes, gaps):
    found = {}
    for b in boxes:
        s = b[4].strip()
        if len(s) > CALLOUT_MAX or not CALLOUT_TEXT.fullmatch(s):
            continue
        pt = pymupdf.Point((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        key = next((k for k, r in gaps.items() if k[0] != b[5] and r.contains(pt)), None)
        if key:
            found.setdefault(key, []).append((b[0], s.split(), b[5]))
    return found


def fill_line(ln, bn, li, gaps, letters, centers):
    parts, pos, used = [], 0, set()
    for gi, m in enumerate(GAP_RUN.finditer(ln)):
        key = (bn, li, gi)
        if key in letters:
            tok = " ".join("{%s}" % ch for _, chs, _ in sorted(letters[key]) for ch in chs)
            used.update(n for _, _, n in letters[key])
        elif key in gaps and any(gaps[key].contains(c) for c in centers):
            tok = "{icon}"
        else:
            continue
        nxt = ln[m.end():m.end() + 1]
        parts += [ln[pos:m.start()], " " + tok + ("" if not nxt or nxt in ".,;:!?)" else " ")]
        pos = m.end()
    return "".join(parts) + ln[pos:], used


def callout_texts(page, boxes):
    texts, taken = {}, set()
    if not any(GAP_RUN.search(b[4]) for b in boxes):
        return texts, taken
    gaps = gap_rects(page, boxes)
    letters = gap_letters(boxes, gaps)
    pics = [pymupdf.Rect(d["rect"]) for d in page.get_drawings()] + \
        [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
    centers = [pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2) for r in pics
               if INLINE_ICON_MIN <= r.width <= INLINE_ICON_MAX and INLINE_ICON_MIN <= r.height <= INLINE_ICON_MAX]
    for b in boxes:
        lines = b[4].split("\n")
        filled = [fill_line(ln, b[5], li, gaps, letters, centers) for li, ln in enumerate(lines)]
        if any(new != old for (new, _), old in zip(filled, lines)):
            texts[b[5]] = "\n".join(new for new, _ in filled)
            for _, used in filled:
                taken |= used
    return texts, taken


def build_gh(doc, survey=False):
    hubs = gh_outline(doc)
    marks, missing = gh_markers(doc, hubs)
    for h in hubs:
        h["name"] = NAMES.make(h["id"], h["title"])
    keys = [(m["page"], m["y"]) for m in marks]

    def owner(pno, y):
        lo, hi, idx = 0, len(keys) - 1, -1
        while lo <= hi:
            mid = (lo + hi) // 2
            if keys[mid] <= (pno, y + 0.5):
                idx, lo = mid, mid + 1
            else:
                hi = mid - 1
        return marks[idx]["hub"] if idx >= 0 else None

    first = marks[0]["page"] if marks else 0
    state = defaultdict(lambda: {"sub": "", "caption": "", "group": ""})
    icons, n_fig = {}, 0

    def register(rect, pno, context):
        pix = doc[pno].get_pixmap(clip=rect + (-1, -1, 1, 1), dpi=144)
        h = icon_hash(pix)
        rec = icons.get(h)
        if rec is None:
            icons[h] = rec = {"h": h, "page": pno + 1, "pix": pix, "contexts": [], "uses": []}
        if context and context not in rec["contexts"] and len(rec["contexts"]) < 4:
            rec["contexts"].append(context)
        return h

    for pno in range(first, len(doc)):
        page = doc[pno]
        header_y, footer_y = 40.0, page.rect.height - 40.0
        bold = bold_blocks(page)
        tabs = page.find_tables().tables
        tboxes = [pymupdf.Rect(t.bbox) for t in tabs]
        boxes = [b for b in page.get_text("blocks") if b[6] == 0 and b[3] > header_y and b[1] < footer_y]
        boxes = [b for b in boxes if not any(tb.contains(pymupdf.Rect(b[:4]).tl + (1, 1)) for tb in tboxes)]
        callouts, taken = callout_texts(page, boxes)
        figs = figure_regions(page, header_y, footer_y, skip=tboxes)

        # 좌측 여백 마크를 가장 많이 겹치는 본문 블록에 붙임. 그 블록 글자를 마크 문맥으로 삼음
        block_icons = defaultdict(list)
        for ib in gh_icon_boxes(page, header_y, footer_y):
            best, best_ov = None, 0.0
            for b in boxes:
                r = pymupdf.Rect(b[:4])
                ov = max(0.0, min(r.y1, ib.y1) - max(r.y0, ib.y0))
                if ov > best_ov:
                    best, best_ov = b, ov
            ctx = join_lines(best[4]) if best is not None and best_ov > 1 else ""
            h = register(ib, pno, ctx)
            if best is not None and best_ov > 1:
                block_icons[best[5]].append(h)

        items = [("B", b[1], b) for b in boxes] + [("T", t.bbox[1], t) for t in tabs]
        items += [("G", f.y0, f) for f in figs]
        items.sort(key=lambda x: (round(x[1], 1), {"B": 0, "G": 1, "T": 2}[x[0]]))

        for kind, y, obj in items:
            hub = owner(pno, y)
            if hub is None:
                continue
            st = state[hub["id"]]
            if kind == "G":
                n_fig += 1
                hub["atoms"].append({"kind": "F", "label": f"그림 {hub['id']} #{n_fig}", "text": "",
                                     "page": pno + 1, "sub": st["sub"], "region": (pno, obj), "icons": []})
                continue
            if kind == "T":
                cap = st["caption"]
                rows = table_rows(obj)
                for row in rows:
                    hub["atoms"].append({"kind": "T", "label": row["label"], "text": row["text"],
                                         "group": st["group"], "table": cap, "page": pno + 1, "sub": st["sub"],
                                         "icons": []})
                continue
            rect = pymupdf.Rect(obj[:4])
            if any(f.contains(rect.tl + (1, 1)) and f.contains(rect.br - (1, 1)) for f in figs):
                continue
            # 판단은 콜아웃을 되돌리기 전의 글(base, raw)로 해서 되돌린 뒤에도 원자 번호가 밀리지 않게 함
            base = join_lines(obj[4])
            if not base:
                continue
            text = join_lines(callouts[obj[5]]) if obj[5] in callouts else base
            gone = obj[5] in taken
            if hub["num"] and obj[0] < page.rect.width * GH_LEFT \
                    and re.match(rf"^{re.escape(hub['num'])}(?:\.|\s|$)", base):
                continue
            if re.match(r"^(?:Table|표)\s*[\dA-Z]+", base):
                st["caption"] = text
                continue
            if re.match(r"^(?:Figure|그림)\s*[\dA-Z]+", base, re.I) and len(base) <= 90:
                hub["atoms"].append({"kind": "F", "label": text, "text": text, "page": pno + 1,
                                     "sub": st["sub"], "region": None, "icons": []})
                continue
            # 굵은 글씨만으로 된 짧은 줄은 소제목으로 봄
            if bold.get(obj[5]) and len(base) <= 80 and not base.startswith(("-", "•")) and not base.endswith("."):
                if not gone:
                    st["sub"] = text
                continue
            prev = hub["atoms"][-1] if hub["atoms"] else None
            # 쪽 경계에서 끊긴 문장은 앞 원자에 이어 붙임
            if prev and prev["kind"] == "P" and re.match(r"^[a-z(\[]", base) \
                    and not re.search(r"[.!?:]$", prev["raw"]):
                prev["raw"] += " " + base
                if not gone:
                    if prev["gone"]:
                        prev.update(text=text, label=text, gone=False)
                    else:
                        prev["text"] = prev["label"] = prev["text"] + " " + text
                prev["icons"] = list(dict.fromkeys(prev["icons"] + block_icons.get(obj[5], [])))
                continue
            # 문단 속으로 되돌린 콜아웃 글자 조각도 번호는 받고(ID 가 밀리지 않게) 노트는 안 씀
            hub["atoms"].append({"kind": "P", "label": text, "text": text, "raw": base, "page": pno + 1,
                                 "sub": st["sub"], "icons": block_icons.get(obj[5], []), "gone": gone})

    # 마크 이름을 정하고 PNG 를 씀 (해시 -> 뜻있는 이름 또는 ICON-<해시16>)
    order = sorted(icons.values(), key=lambda r: (r["page"], r["h"]))
    mark_ids = set()
    for rec in order:
        nm = ICON_NAMES.get(rec["h"])
        rec["id"] = unique_id(f"ICON-{slug(nm, 24)}" if nm else f"ICON-{rec['h']}", mark_ids)
        rec["title"] = f"마크: {nm}" if nm else f"마크 {rec['h']}"
        rec["name"] = NAMES.make(rec["id"], "")
        save_png(OUT / "marks" / "images" / f"{rec['name']}.png", rec["pix"])
    by_hash = {r["h"]: r for r in order}

    for h in hubs:
        counters = defaultdict(int)
        for a in h["atoms"]:
            counters[a["kind"]] += 1
            a["id"] = f"{h['id']}-{a['kind']}{counters[a['kind']]:02d}"
            if not a.get("gone"):
                a["name"] = NAMES.make(a["id"], " ".join((a["label"] or a["text"]).split()[:8]))
        h["atoms"] = [a for a in h["atoms"] if not a.get("gone")]
    flat = [(h, a) for h in hubs for a in h["atoms"]]
    img_dir = OUT / "gh" / "images"
    for _, a in flat:
        if a.get("region"):
            pno, r = a["region"]
            a["image"] = f"{a['name']}.png"
            save_png(img_dir / a["image"], doc[pno].get_pixmap(clip=r + (-2, -2, 2, 2), dpi=110))

    by_num = {h["num"]: h for h in hubs if h["num"]}
    for i, (h, a) in enumerate(flat):
        refs = []
        for num in re.findall(r"\b(?:Section|Rules?)\s+(\d+(?:\.\d+)+)", a["text"] or ""):
            t = by_num.get(num)
            if t and t is not h and t["name"] not in refs:
                refs.append(t["name"])
        lines = [f"# {a['id']} {short(a['label'] or a['text'], 80)}", ""]
        if a["kind"] == "T":
            lines.append(f"> **{safe_md(a['label'] or '(빈칸)')}**: {safe_md(a['text'])}")
        else:
            lines.append(f"> {safe_md(a['text'] or a['label'])}")
        lines.append("")
        if a.get("image"):
            lines += [f"![{safe_md(short(a['label'], 60))}](../../images/{a['image']})", ""]
        lines.append(f"- 유형: {KIND_NAME[a['kind']]}")
        lines.append(f"- 위치: {link(h['name'])} · {h['num'] + ' ' if h['num'] else ''}{h['title']} · "
                     f"원문 {a['page']}쪽")
        if a.get("sub"):
            lines.append(f"- 소제목: {safe_md(a['sub'])}")
        if a["kind"] == "T":
            lines.append(f"- 표: {safe_md(a['table'] or '(제목 없음)')}"
                         + (f" · 묶음: {a['group']}" if a.get("group") else ""))
        ic = [by_hash[x] for x in dict.fromkeys(a.get("icons", [])) if x in by_hash]
        if ic:
            lines.append("- 마크: " + ", ".join(link(r["name"]) for r in ic))
            for r in ic:
                if a["name"] not in r["uses"]:
                    r["uses"].append(a["name"])
        if refs:
            lines.append("- 참조: " + ", ".join(link(n) for n in refs))
        nav = []
        if i > 0 and flat[i - 1][0] is h:
            nav.append(f"앞 원자 {link(flat[i - 1][1]['name'])}")
        if i + 1 < len(flat) and flat[i + 1][0] is h:
            nav.append(f"뒤 원자 {link(flat[i + 1][1]['name'])}")
        if nav:
            lines.append("- " + " · ".join(nav))
        write(OUT / "gh" / "atoms" / h["top"]["id"] / f"{a['name']}.md",
              {"title": f"{a['id']} {short(a['label'] or a['text'], 70)}", "id": a["id"],
               "type": KIND_NAME[a["kind"]],
               "source": f"{GH_DOC} {h['num'] + ' ' if h['num'] else ''}{h['title']} p.{a['page']}"},
              "\n".join(lines))

    for h in hubs:
        parent = link(h["parent"]["name"]) if h["parent"] else link("README")
        lines = [f"# {h['id']} {h['title']}", "",
                 f"> {GH_DOC} 의 {h['num'] + ' ' if h['num'] else ''}{h['title']}. 원문 {h['page']}쪽. "
                 f"원자 {len(h['atoms'])}개.", "", f"- 상위: {parent}"]
        if h["children"]:
            lines.append("- 하위 절: " + ", ".join(link(c["name"]) for c in h["children"]))
        if h["atoms"]:
            lines += ["", "## 원자 (문서 순서)", ""]
            sub = ""
            for a in h["atoms"]:
                if a.get("sub") and a["sub"] != sub:
                    sub = a["sub"]
                    lines += ["", f"### {safe_md(sub)}", ""]
                label = f"{a['label']}: {a['text']}" if a["kind"] in "TF" else a["text"]
                lines.append(f"1. {link(a['name'])} [{KIND_NAME[a['kind']]}] {safe_md(short(label))}")
        write(OUT / "gh" / "hubs" / f"{h['name']}.md",
              {"title": f"{h['id']} {h['title']}", "id": h["id"],
               "type": "장 허브" if h["parent"] is None else "절 허브",
               "source": f"{GH_DOC} p.{h['page']}"}, "\n".join(lines))

    for rec in order:
        lines = [f"# {rec['name']} {rec['title']}", "",
                 f"> {rec['title']}. {GH_DOC} 본문에 글자 사이 마크로 나옴. 첫 등장 원문 {rec['page']}쪽.",
                 "", f"![{safe_md(rec['title'])}](images/{rec['name']}.png)", "", "- 유형: 마크"]
        if rec["contexts"]:
            lines.append("- 문맥: " + safe_md(short(" / ".join(rec["contexts"]), 200)))
        if rec["uses"]:
            lines.append("- 쓰는 곳: " + ", ".join(link(n) for n in rec["uses"][:20])
                         + (f" 외 {len(rec['uses']) - 20}곳" if len(rec["uses"]) > 20 else ""))
        write(OUT / "marks" / f"{rec['name']}.md",
              {"title": rec["title"], "id": rec["id"], "type": "마크",
               "source": f"{GH_DOC} p.{rec['page']}"}, "\n".join(lines))

    if survey:
        SURVEY.mkdir(parents=True, exist_ok=True)
        out = ["# GH 룰북 좌측 여백 마크 조사", "",
               "> ICON_NAMES 에 채울 해시와 등장 문맥임. 이름을 넣으면 마크 노트가 그 이름을 갖음.", ""]
        for rec in order:
            out += [f"## {rec['h']}  (앞 8자 {rec['h'][:8]}, 첫 {rec['page']}쪽, {len(rec['uses'])}곳)", "",
                    f"- 문맥: {short(' / '.join(rec['contexts']), 160) or '(없음)'}", ""]
        (SURVEY / "icons.md").write_text("\n".join(out), encoding="utf-8")

    kinds = defaultdict(int)
    for _, a in flat:
        kinds[a["kind"]] += 1
    stats = {"hubs": len(hubs), "atoms": len(flat), "kinds": dict(kinds), "marks": len(order),
             "missing": missing}
    return stats, [h for h in hubs if h["parent"] is None]


# ---------- 미니어처 라벨 ----------

def build_labels(doc):
    hubs, atoms = [], []
    for pno in range(len(doc)):
        page = doc[pno]
        heads = [ln for ln in page_lines(page) if ln["size"] >= 13]
        labels = []
        for info in page.get_image_info():
            r = pymupdf.Rect(info["bbox"])
            if 30 <= r.width <= 90 and 30 <= r.height <= 90:
                labels.append(r)
        labels = cluster_boxes(labels, gap=3)
        labels.sort(key=lambda r: (round(r.y0 / 6), r.x0))
        for r in labels:
            head = next((h for h in heads if h["y0"] < r.y0 + 2), None)
            cat = clean(head["text"]) if head else LBL_DOC
            hub = next((h for h in hubs if h["title"] == cat), None)
            if hub is None:
                hub = {"id": f"GHL-{slug(cat, 24).upper()}", "title": cat,
                       "name": NAMES.make(f"GHL-{slug(cat, 24).upper()}", cat), "atoms": []}
                hubs.append(hub)
            txt = clean(page.get_text("text", clip=r + (-2, -2, 2, 2)))
            atoms.append({"hub": hub, "rect": (pno, r), "text": txt})
    for i, a in enumerate(atoms, 1):
        hub = a["hub"]
        a["id"] = f"{hub['id']}-L{i:02d}"
        a["name"] = NAMES.make(a["id"], a["text"] or "label")
        pno, r = a["rect"]
        a["image"] = f"{a['name']}.png"
        save_png(OUT / "labels" / "images" / a["image"], doc[pno].get_pixmap(clip=r + (-2, -2, 2, 2), dpi=160))
        hub["atoms"].append(a)
    for hub in hubs:
        for j, a in enumerate(hub["atoms"]):
            lines = [f"# {a['id']} {safe_md(a['text'] or '라벨')}", "",
                     f"> {safe_md(a['text'] or '밑판 라벨 그림')}", "",
                     f"![{safe_md(a['text'] or a['id'])}](../../images/{a['image']})", "",
                     "- 유형: 밑판 라벨", f"- 위치: {link(hub['name'])} · 원문 {a['rect'][0] + 1}쪽"]
            nav = []
            if j > 0:
                nav.append(f"앞 라벨 {link(hub['atoms'][j - 1]['name'])}")
            if j + 1 < len(hub["atoms"]):
                nav.append(f"뒤 라벨 {link(hub['atoms'][j + 1]['name'])}")
            if nav:
                lines.append("- " + " · ".join(nav))
            write(OUT / "labels" / "atoms" / hub["id"] / f"{a['name']}.md",
                  {"title": f"{a['id']} {short(a['text'] or '라벨', 70)}", "id": a["id"], "type": "밑판 라벨",
                   "source": f"{LBL_DOC} p.{a['rect'][0] + 1}"}, "\n".join(lines))
    for hub in hubs:
        lines = [f"# {hub['id']} {hub['title']}", "",
                 f"> {LBL_DOC} 의 {hub['title']} 묶음. 밑판 라벨 {len(hub['atoms'])}개.", "",
                 f"- 상위: {link('README')}"]
        lines += [f"- {link(a['name'])} {safe_md(a['text'] or a['id'])}" for a in hub["atoms"]]
        write(OUT / "labels" / "hubs" / f"{hub['name']}.md",
              {"title": f"{hub['id']} {hub['title']}", "id": hub["id"], "type": "묶음 허브",
               "source": LBL_DOC}, "\n".join(lines))
    return {"hubs": len(hubs), "atoms": len(atoms), "kinds": {"I": len(atoms)}, "missing": []}


# ---------- 몬스터 AI (한국어) ----------

AI_Q = re.compile(r"^문제\s*(\d+)")
AI_A = re.compile(r"^정답")
AI_E = re.compile(r"^해설")
AI_OPT = re.compile(r"^(?:[①-⑳]|\(?\d{1,2}\)|\d{1,2}[.)]|[가-힣][.)])\s*")


def build_ai(doc):
    hubs, cur = [], None

    def new_hub(ident, title, page):
        nonlocal cur
        cur = {"id": ident, "title": title, "name": NAMES.make(ident, title), "page": page, "atoms": []}
        hubs.append(cur)

    atom = [None]

    def flush():
        a = atom[0]
        if a and a["hub"] and a["lines"]:
            a["hub"]["atoms"].append(a)
        atom[0] = None

    for pno in range(len(doc)):
        page = doc[pno]
        header_y, footer_y = 30.0, page.rect.height - 30.0
        lines = sorted(page_lines(page), key=lambda l: (round(l["y0"], 1), l["x0"]))
        tboxes = [pymupdf.Rect(t.bbox) for t in page.find_tables().tables]
        figs = figure_regions(page, header_y, footer_y, min_w=90, min_h=60, skip=tboxes)
        for ln in lines:
            s = ln["text"]
            m = AI_Q.match(s)
            if m:
                flush()
                new_hub(f"GAI-{int(m.group(1)):02d}", f"문제 {int(m.group(1))}", pno + 1)
                atom[0] = {"kind": "P", "hub": cur, "lines": [AI_Q.sub("", s).strip()], "page": pno + 1}
                continue
            if cur is None:
                continue
            if AI_A.match(s):
                flush()
                atom[0] = {"kind": "A", "hub": cur, "lines": [AI_A.sub("", s).strip()], "page": pno + 1}
                continue
            if AI_E.match(s):
                flush()
                atom[0] = {"kind": "E", "hub": cur, "lines": [AI_E.sub("", s).strip()], "page": pno + 1}
                continue
            if AI_OPT.match(s):
                if not atom[0] or atom[0]["kind"] == "I":
                    if not atom[0]:
                        atom[0] = {"kind": "I", "hub": cur, "lines": [], "page": pno + 1}
                else:
                    flush()
                    atom[0] = {"kind": "I", "hub": cur, "lines": [], "page": pno + 1}
                atom[0]["lines"].append(s)
                continue
            if not atom[0]:
                atom[0] = {"kind": "P", "hub": cur, "lines": [], "page": pno + 1}
            atom[0]["lines"].append(s)
        flush()
        if figs and cur is not None:
            for r in figs:
                cur["atoms"].append({"kind": "F", "label": "", "text": "", "lines": [],
                                     "page": pno + 1, "region": (pno, r), "hub": cur})

    for h in hubs:
        counters = defaultdict(int)
        for a in h["atoms"]:
            counters[a["kind"]] += 1
            a["id"] = f"{h['id']}-{a['kind']}{counters[a['kind']]:02d}"
            a["text"] = join_lines("\n".join(a.get("lines") or []))
            a["label"] = a["text"] or f"그림 {a['page']}쪽"
            a["name"] = NAMES.make(a["id"], " ".join(a["label"].split()[:8]))
    flat = [(h, a) for h in hubs for a in h["atoms"]]
    for _, a in flat:
        if a.get("region"):
            pno, r = a["region"]
            a["image"] = f"{a['name']}.png"
            save_png(OUT / "ai" / "images" / a["image"], doc[pno].get_pixmap(clip=r + (-2, -2, 2, 2), dpi=110))
    for h, a in flat:
        lines = [f"# {a['id']} {short(a['label'], 80)}", "",
                 f"> {safe_md(a['text']) if a['text'] else '해당 문제의 그림'}", ""]
        if a.get("image"):
            lines += [f"![{safe_md(short(a['label'], 60))}](../images/{a['image']})", ""]
        lines.append(f"- 유형: {KIND_NAME[a['kind']]}")
        lines.append(f"- 위치: {link(h['name'])} · 원문 {a['page']}쪽")
        write(OUT / "ai" / "atoms" / f"{a['name']}.md",
              {"title": f"{a['id']} {short(a['label'], 70)}", "id": a["id"], "type": KIND_NAME[a["kind"]],
               "source": f"{AI_DOC} {h['title']} p.{a['page']}"}, "\n".join(lines))
    for h in hubs:
        lines = [f"# {h['id']} {h['title']}", "",
                 f"> {AI_DOC} 의 {h['title']}. 원문 {h['page']}쪽. 원자 {len(h['atoms'])}개.", "",
                 f"- 상위: {link('README')}", "", "## 원자 (문서 순서)", ""]
        lines += [f"1. {link(a['name'])} [{KIND_NAME[a['kind']]}] {safe_md(short(a['label']))}"
                  for a in h["atoms"]]
        write(OUT / "ai" / "hubs" / f"{h['name']}.md",
              {"title": f"{h['id']} {h['title']}", "id": h["id"], "type": "문제 허브",
               "source": f"{AI_DOC} p.{h['page']}"}, "\n".join(lines))
    kinds = defaultdict(int)
    for _, a in flat:
        kinds[a["kind"]] += 1
    return {"hubs": len(hubs), "atoms": len(flat), "kinds": dict(kinds), "missing": []}


# ---------- 1인용 시나리오책자 (한국어) ----------

SOLO_FIELD = re.compile(r"^(목표|필요\s*조건|도입부|결말|보상|특수\s*규칙|설정|시나리오|개요)\s*:?\s*(.*)$")


def build_solo(doc):
    hubs, cur = [], None

    ids = set()

    def new_hub(title, page):
        nonlocal cur
        # 차례 쪽의 점선 줄(....3)은 본문 시나리오 번호(3)와 ID 가 겹치므로 따로 이름 붙임
        leader = re.fullmatch(r"[.…·\s]+(\d+)", title)
        base = f"GSO-TOC-{leader.group(1)}" if leader else f"GSO-{slug(title, 28).upper()}"
        ident = unique_id(base, ids)
        cur = {"id": ident, "title": title, "name": NAMES.make(ident, title), "page": page, "atoms": []}
        hubs.append(cur)

    atom = [None]
    sub = [""]

    def flush():
        a = atom[0]
        if a and a["lines"]:
            a["hub"]["atoms"].append({k: a[k] for k in ("kind", "hub", "sub", "page")} |
                                     {"text": join_lines("\n".join(a["lines"])), "region": a.get("region")})
        atom[0] = None

    for pno in range(len(doc)):
        page = doc[pno]
        header_y, footer_y = 30.0, page.rect.height - 30.0
        lines = sorted(page_lines(page), key=lambda l: (round(l["y0"], 1), l["x0"]))
        tboxes = [pymupdf.Rect(t.bbox) for t in page.find_tables().tables]
        figs = figure_regions(page, header_y, footer_y, min_w=110, min_h=80, skip=tboxes)
        for ln in lines:
            s = ln["text"]
            if ln["size"] >= 18 and len(s) <= 40:
                flush()
                new_hub(s, pno + 1)
                sub[0] = ""
                continue
            if cur is None:
                new_hub(SOLO_DOC, pno + 1)
            m = SOLO_FIELD.match(s)
            if m and len(s) <= 30:
                flush()
                sub[0] = clean(m.group(1))
                if m.group(2):
                    atom[0] = {"kind": "P", "hub": cur, "lines": [clean(m.group(2))], "sub": sub[0],
                               "page": pno + 1, "region": None}
                continue
            if not atom[0]:
                atom[0] = {"kind": "P", "hub": cur, "lines": [], "sub": sub[0], "page": pno + 1, "region": None}
            atom[0]["lines"].append(s)
        flush()
        if figs and cur is not None:
            for r in figs:
                cur["atoms"].append({"kind": "F", "label": "", "text": "", "sub": sub[0],
                                     "page": pno + 1, "region": (pno, r), "hub": cur})
    for h in hubs:
        counters = defaultdict(int)
        for a in h["atoms"]:
            counters[a["kind"]] += 1
            a["id"] = f"{h['id']}-{a['kind']}{counters[a['kind']]:02d}"
            a["label"] = a.get("text") or f"지도 {a['page']}쪽"
            a["name"] = NAMES.make(a["id"], " ".join(a["label"].split()[:8]))
    flat = [(h, a) for h in hubs for a in h["atoms"]]
    for _, a in flat:
        if a.get("region"):
            pno, r = a["region"]
            a["image"] = f"{a['name']}.png"
            save_png(OUT / "solo" / "images" / a["image"], doc[pno].get_pixmap(clip=r + (-2, -2, 2, 2), dpi=110))
    for h, a in flat:
        lines = [f"# {a['id']} {short(a['label'], 80)}", "",
                 f"> {safe_md(a['text']) if a['text'] else '시나리오 지도 그림'}", ""]
        if a.get("image"):
            lines += [f"![{safe_md(short(a['label'], 60))}](../images/{a['image']})", ""]
        lines.append(f"- 유형: {KIND_NAME[a['kind']]}")
        lines.append(f"- 위치: {link(h['name'])} · 원문 {a['page']}쪽")
        if a.get("sub"):
            lines.append(f"- 항목: {safe_md(a['sub'])}")
        write(OUT / "solo" / "atoms" / f"{a['name']}.md",
              {"title": f"{a['id']} {short(a['label'], 70)}", "id": a["id"], "type": KIND_NAME[a["kind"]],
               "source": f"{SOLO_DOC} {h['title']} p.{a['page']}"}, "\n".join(lines))
    for h in hubs:
        lines = [f"# {h['id']} {h['title']}", "",
                 f"> {SOLO_DOC} 의 {h['title']}. 원문 {h['page']}쪽. 원자 {len(h['atoms'])}개.", "",
                 f"- 상위: {link('README')}", "", "## 원자 (문서 순서)", ""]
        prev = ""
        for a in h["atoms"]:
            if a.get("sub") and a["sub"] != prev:
                prev = a["sub"]
                lines += ["", f"### {safe_md(prev)}", ""]
            lines.append(f"1. {link(a['name'])} [{KIND_NAME[a['kind']]}] {safe_md(short(a['label']))}")
        write(OUT / "solo" / "hubs" / f"{h['name']}.md",
              {"title": f"{h['id']} {h['title']}", "id": h["id"], "type": "시나리오 허브",
               "source": f"{SOLO_DOC} p.{h['page']}"}, "\n".join(lines))
    kinds = defaultdict(int)
    for _, a in flat:
        kinds[a["kind"]] += 1
    return {"hubs": len(hubs), "atoms": len(flat), "kinds": dict(kinds), "missing": []}


# ---------- FAQ (마크다운) ----------

FAQ_H = re.compile(r"^(#{2,4})\s+(.*)$")
BULLET = re.compile(r"^(\s*)([-*+])\s+")
ANCHOR = re.compile(r"\[([^\]]+)\]\(#[^)]*\)")


def faq_ident(pfx, lvl, title, chapter, sec, used):
    num, text = "", title
    if lvl == 2:
        m = re.match(r"^(\d+)\.\d*\s+(.*)$", title)
        ident = f"{pfx}-{m.group(1)}" if m else f"{pfx}-APX-{slug(title, 24)}"
        if m:
            num, text = m.group(1), m.group(2).strip()
    elif lvl == 3 and chapter:
        m = re.match(r"^(\d+)\.(\d+)\s+(.*)$", title)
        ident = f"{pfx}-{m.group(1)}-{m.group(2)}" if m else f"{chapter['id']}-{slug(title, 24)}"
        if m:
            num, text = f"{m.group(1)}.{m.group(2)}", m.group(3).strip()
    else:
        base = sec["id"] if sec else (chapter["id"] if chapter else pfx)
        ident = f"{base}-{slug(title, 24)}"
    while ident in used:
        ident += "b"
    used.add(ident)
    return ident, num, text


def split_faq_block(lines):
    # 굵은 질문이 있는 Q&A 문단은 통째로, 목록은 최상위 항목마다 하나의 원자로 나눔
    if "**" in "\n".join(lines):
        return [lines]
    tops = [i for i, ln in enumerate(lines) if BULLET.match(ln) and not BULLET.match(ln).group(1)]
    if len(tops) > 1:
        return [lines[i:(tops[k + 1] if k + 1 < len(tops) else len(lines))] for k, i in enumerate(tops)]
    return [lines]


def build_faq(md_path, pfx, doc_title, url):
    lines = md_path.read_text(encoding="utf-8").split("\n")
    hubs, used, blocks = [], set(), []
    chapter, sec, cur, in_toc = None, None, None, False
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("### Table of Contents"):
            in_toc = True
            i += 1
            continue
        m = FAQ_H.match(s)
        if m:
            lvl, title = len(m.group(1)), re.sub(r"^\*\*(.*)\*\*$", r"\1", m.group(2).strip())
            if in_toc:
                if lvl == 2:
                    in_toc = False
                else:
                    i += 1
                    continue
            ident, num, text = faq_ident(pfx, lvl, title, chapter, sec, used)
            parent = None if lvl == 2 else (chapter if lvl == 3 else (sec or chapter))
            hub = {"id": ident, "num": num, "title": text, "level": lvl, "parent": parent,
                   "children": [], "atoms": []}
            if parent:
                parent["children"].append(hub)
            if lvl == 2:
                chapter, sec = hub, None
            elif lvl == 3:
                sec = hub
            hubs.append(hub)
            cur = hub
            i += 1
            continue
        if in_toc or not s:
            i += 1
            continue
        block = []
        while i < len(lines) and lines[i].strip() and not FAQ_H.match(lines[i].strip()):
            block.append(lines[i].rstrip())
            i += 1
        if cur and block:
            blocks.append((cur, block))
    for h in hubs:
        h["name"] = NAMES.make(h["id"], h["title"])

    counts, flat = defaultdict(int), []
    for hub, block in blocks:
        for part in split_faq_block(block):
            text = "\n".join(part).strip()
            if not text:
                continue
            kind = "Q" if "**" in text else ("I" if BULLET.match(part[0]) else "P")
            counts[hub["id"]] += 1
            label = None
            for ln in part:
                g = re.search(r"\*\*(.+?)\*\*", ln)
                if g:
                    label = clean(g.group(1))
                    break
            atoms = {"kind": kind, "text": ANCHOR.sub(r"\1", text), "label": label or short(text, 80),
                     "id": f"{hub['id']}-{kind}{counts[hub['id']]:02d}"}
            atoms["name"] = NAMES.make(atoms["id"], atoms["label"])
            flat.append((hub, atoms))
            hub["atoms"].append(atoms)

    for i, (hub, a) in enumerate(flat):
        out = [f"# {a['id']} {short(a['label'], 80)}", ""]
        out += [f"> {safe_md(x)}" for x in a["text"].split("\n")]
        out += ["", f"- 유형: {KIND_NAME[a['kind']]}",
                f"- 위치: {link(hub['name'])} · {hub['num'] + ' ' if hub['num'] else ''}{hub['title']}"]
        nav = []
        if i > 0 and flat[i - 1][0] is hub:
            nav.append(f"앞 원자 {link(flat[i - 1][1]['name'])}")
        if i + 1 < len(flat) and flat[i + 1][0] is hub:
            nav.append(f"뒤 원자 {link(flat[i + 1][1]['name'])}")
        if nav:
            out.append("- " + " · ".join(nav))
        write(OUT / pfx.lower() / "atoms" / hub["id"] / f"{a['name']}.md",
              {"title": f"{a['id']} {short(a['label'], 70)}", "id": a["id"], "type": KIND_NAME[a["kind"]],
               "source": f"{doc_title} {hub['num'] + ' ' if hub['num'] else ''}{hub['title']}"}, "\n".join(out))

    tops = [h for h in hubs if h["parent"] is None]
    for h in hubs:
        parent = link(h["parent"]["name"]) if h["parent"] else link("README")
        out = [f"# {h['id']} {h['title']}", "",
               f"> {doc_title} 의 {h['num'] + ' ' if h['num'] else ''}{h['title']}. 원자 {len(h['atoms'])}개.",
               "", f"- 상위: {parent}"]
        if h["children"]:
            out.append("- 하위 절: " + ", ".join(link(c["name"]) for c in h["children"]))
        if h["atoms"]:
            out += ["", "## 원자 (문서 순서)", ""]
            out += [f"1. {link(a['name'])} [{KIND_NAME[a['kind']]}] {safe_md(short(a['label']))}"
                    for a in h["atoms"]]
        write(OUT / pfx.lower() / "hubs" / f"{h['name']}.md",
              {"title": f"{h['id']} {h['title']}", "id": h["id"],
               "type": "장 허브" if h["parent"] is None else "절 허브", "source": doc_title}, "\n".join(out))

    idx = ["# " + doc_title + " 색인", "", f"> {doc_title}. 받은 곳 {url} ({TODAY}).",
           "", f"- 상위: {link('README')}", ""]
    idx += [f"- {link(h['name'])} {h['num'] + ' ' if h['num'] else ''}{h['title']}" for h in tops]
    write(OUT / pfx.lower() / "hubs" / f"{pfx}-INDEX.md",
          {"title": f"{doc_title} 색인", "id": f"{pfx}-INDEX", "type": "색인", "source": doc_title},
          "\n".join(idx))

    kinds = defaultdict(int)
    for _, a in flat:
        kinds[a["kind"]] += 1
    return {"hubs": len(hubs), "atoms": len(flat), "kinds": dict(kinds), "missing": []}


# ---------- README / 색인 ----------

def write_root(st, gh_roots):
    lines = ["# 글룸헤이븐·프로스트헤이븐 규칙 원문 원자 그래프", "",
             "> 규칙서 PDF 4종과 FAQ 마크다운 2종을 원자 노트로 나누고 마크다운 링크로 이은 그래프임. "
             "원문 글자와 그림·마크를 모두 담았으므로 원본 PDF 없이 읽고 검색함.", "",
             "## 출처", "",
             f"- GH 룰북: {GH_DOC}. 82쪽. `raw/GH-Rule-Book.pdf`",
             f"- 미니어처 라벨: {LBL_DOC}. 1쪽. "
             "`raw/Gloomhaven_MiniatureBaseLabels_Summons-and-Characters_EN.pdf`",
             f"- 몬스터 AI: {AI_DOC}. 15쪽. `raw/Gloomhaven_Monster_AI_KR_ver2.pdf`",
             f"- 1인용 시나리오: {SOLO_DOC}. 24쪽. `raw/글룸헤이븐_1인용_시나리오책자.pdf`",
             f"- 프로스트헤이븐 FAQ: {FH_DOC}. {FH_URL}",
             f"- 글룸헤이븐 2판 FAQ: {GH2_DOC}. {GH2_URL}",
             f"- 재생성: `raw/` 에 원문을 두고 `python scripts/build_fh_doc_graph.py` 를 실행함 ({TODAY})",
             "", "## 구성", ""]
    for key, label in (("gh", "GH 룰북"), ("labels", "미니어처 라벨"), ("ai", "몬스터 AI"),
                       ("solo", "1인용 시나리오"), ("fhfaq", "프로스트헤이븐 FAQ"),
                       ("gh2faq", "글룸헤이븐 2판 FAQ")):
        s = st.get(key, {})
        detail = ", ".join(f"{KIND_NAME.get(k, k)} {v}" for k, v in sorted(s.get("kinds", {}).items()))
        lines.append(f"- {label}: 허브 {s.get('hubs', 0)}개, 원자 {s.get('atoms', 0)}개 ({detail})")
    lines += [f"- 마크: {st.get('gh', {}).get('marks', 0)}종 "
              "(같은 모양은 PNG 한 장과 노트 하나로 묶고 본문 원자가 링크)", "",
              "## 원자 규칙", "",
              "- 문단 원자는 원문 문단 하나, 표 행 원자는 표 한 행, 그림 원자는 그림과 그 그림 PNG 임.",
              "- 마크(상태·원소 아이콘)는 같은 모양이 여러 쪽에 반복돼도 해시별로 한 노트로 묶음.",
              "- FAQ 원자는 질의응답 한 벌(Q) 또는 목록의 최상위 항목 하나(I) 또는 문단 하나(P) 임.",
              "- 인용(> 줄)은 원문 글자 그대로임. 문단 속 아이콘 자리만 콜아웃 글자({a}, {d} 따위)나 {icon} 으로 "
              "표시함. 원문 쪽 번호는 각 원자의 \"원문 N쪽\" 임.", "",
              "## ID 규칙", "",
              "- GH-3-2: 룰북 3.2절 허브. GH-3-2-P05: 그 절의 다섯째 문단. T 는 표 행, F 는 그림. "
              "문단 속으로 합친 콜아웃 글자 조각의 번호는 비워 둠(P05 다음이 P07 일 수 있음)",
              "- GHL-<묶음>-L07: 미니어처 밑판 라벨 일곱째. GAI-<문제>-A01: 몬스터 AI 정답",
              "- GSO-<시나리오>-P03: 1인용 시나리오 문단. GSO-TOC-<쪽>: 시나리오 차례의 점선 줄 hub",
              "- FHF-3-2-Q04: 프로스트헤이븐 FAQ 질의응답. G2F-1-...: 글룸헤이븐 2판 FAQ",
              "- ICON-<이름>: 마크 노트. 이름을 아직 못 붙인 마크는 ICON-<해시16>", "",
              "## 태그", "",
              "- 문서 태그: gh-rulebook, gh-miniature-labels, gh-monster-ai, gh-solo, fh-faq, gh2e-faq, gh-mark",
              "- 장 태그(gh-ch3, fhf-ch8 처럼 ID 앞자리의 장 번호)와 유형 태그(문단, 표-행, 그림, 질의응답 등)",
              "- 검색 근거가 아닌 노트는 역할 태그와 search-skip 이 함께 붙음. 검색 index 를 만들 때 search-skip 노트를 빼면 됨",
              "- role-nav: README, 색인, hub. role-asset: 마크 노트와 그림 노트. "
              "role-answer-key: 몬스터 AI 문제의 정답과 해설",
              "- role-fragment: 인용이 12자 이하이고 4글자 이상인 낱말이 없는 조각(hex 지도의 글자, 쪽 번호 따위)", "",
              "## codegraph 사용", "",
              "이 폴더를 루트로 색인함. 루트의 .codegraphignore 가 마크다운만 남기므로 코드 노드가 0개가 되어 "
              "문서 링크 그래프(doc 노드와 doc_link 연결선)가 자동으로 만들어짐.", "",
              '1. 색인: `CODEGRAPH_NO_WATCH=1 codegraph init "<이 폴더>" --with-docs`',
              '2. 검색: `CODEGRAPH_NO_WATCH=1 codegraph docs "<질의>" -p "<이 폴더>" --json --limit 5 --no-sync`. '
              '그래프를 다시 만든 뒤 첫 검색에서만 `--no-sync` 를 뺌',
              '3. 이웃 노트: `codegraph backlinks <노트 이름> -p "<이 폴더>"`',
              '4. 한국어 질의: `python D:\\Fork\\KIT\\tools\\doc-graph\\ko_en_query_expand.py -p "<이 폴더>" "<질의>"`. '
              '룰북과 FAQ 원문이 영어라 한글만 있는 질의는 못 찾는 경우가 많아 한영 용어집으로 영어 용어를 붙여 줌. '
              '용어집(`D:\\Fork\\KIT\\tools\\doc-graph\\glossary-ko-en.json`)은 지금 네트워크 장비 용어라 '
              '글룸헤이븐 용어(예: 원소, 상태이상, 시나리오, 개인임무)를 더해야 함. '
              '정책은 KIT `references/DOC_GRAPH_POLICY.md`', "", "## 색인", "",
              f"- {link('FHF-INDEX')} 프로스트헤이븐 FAQ 색인",
              f"- {link('G2F-INDEX')} 글룸헤이븐 2판 FAQ 색인", "", "## GH 룰북 장", ""]
    lines += [f"- {link(h['name'])} {h['num'] + ' ' if h['num'] else ''}{h['title']}" for h in gh_roots]
    write(OUT / "README.md", {"title": "글룸헤이븐·프로스트헤이븐 규칙 원문 원자 그래프", "id": "README",
                              "type": "색인", "source": "원자 그래프 뿌리"}, "\n".join(lines))
    (OUT / ".codegraphignore").write_text(
        "# 글룸헤이븐 규칙 원문 그래프는 마크다운만 색인함\n# 모든 파일을 먼저 제외함 (그림, 이 파일 포함)\n*\n"
        "# 폴더는 다시 포함해 하위 폴더의 .md까지 내려가게 함\n!*/\n# 마크다운만 다시 포함함\n!*.md\n", encoding="utf-8")


def parse_args():
    ap = argparse.ArgumentParser(description="규칙 원문을 원자 노트 그래프로 분해함")
    ap.add_argument("--survey", action="store_true", help="마크 해시와 문맥을 _survey/icons.md 에 적음")
    ap.add_argument("--out", type=Path, default=OUT, help="노트를 쓸 폴더 (기본: <프로젝트>/wiki)")
    return ap.parse_args()


def main():
    global OUT
    sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    OUT = args.out.resolve()
    survey = args.survey
    for sub in ("gh", "labels", "ai", "solo", "fhf", "g2f", "marks"):
        shutil.rmtree(OUT / sub, ignore_errors=True)
    OUT.mkdir(parents=True, exist_ok=True)
    st = {}
    with pymupdf.open(GH_PDF) as d:
        st["gh"], gh_roots = build_gh(d, survey)
    with pymupdf.open(LBL_PDF) as d:
        st["labels"] = build_labels(d)
    with pymupdf.open(AI_PDF) as d:
        st["ai"] = build_ai(d)
    with pymupdf.open(SOLO_PDF) as d:
        st["solo"] = build_solo(d)
    st["fhfaq"] = build_faq(FH_FAQ, "FHF", FH_DOC, FH_URL)
    st["gh2faq"] = build_faq(GH2_FAQ, "G2F", GH2_DOC, GH2_URL)
    write_root(st, gh_roots)
    sys.path.insert(0, str(Path(__file__).parent))
    import okf_enrich_fh_graph
    okf_enrich_fh_graph.main(apply=True, root=OUT)
    for k, v in st.items():
        print(k, {kk: (vv if not isinstance(vv, list) else len(vv)) for kk, vv in v.items()})
    print("GH 제목 위치를 못 찾은 절", len(st["gh"]["missing"]), st["gh"]["missing"][:20])
    print("마크 이름을 채우려면 --survey 로 _survey/icons.md 를 봄")


if __name__ == "__main__":
    main()
