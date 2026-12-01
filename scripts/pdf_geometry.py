# -*- coding: utf-8 -*-
"""PDF 쪽의 사각형 묶기와 도형이 보이는 영역 계산.

build_fh_doc_graph.py 와 gh_icon_legend.py 가 같이 씀.
"""
from collections import defaultdict

import pymupdf


def cluster(rects, cell=4, gap=4):
    # 겹치거나 gap 안으로 붙은 사각형을 grid cell 단위로 묶음. 쌍마다 비교하면 그림이 많은 쪽에서 너무 느림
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
