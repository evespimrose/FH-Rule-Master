# -*- coding: utf-8 -*-
"""글룸헤이븐·프로스트헤이븐 원자 그래프 노트를 OKF 형태로 보강함.

frontmatter 에 description(100자 이하), tags, resource(source 별칭)를 넣고,
본문의 [[이름]] 을 상대 경로 마크다운 링크 [이름](경로.md) 로 바꿈.
여러 번 돌려도 결과가 같음.

build_fh_doc_graph.py 가 끝에서 okf_enrich_fh_graph.main(apply=True, root=<--out 폴더>) 로 직접 부름.
따로 돌릴 때: python scripts/okf_enrich_fh_graph.py [<그래프 폴더>] [--apply]
  (폴더를 안 주면 <프로젝트>/wiki 를 씀. --apply 없이 돌리면 바뀔 개수만 보여줌)
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "wiki"
WIKI = re.compile(r"\[\[([^\]|#^]+)\]\]")
FENCE = re.compile(r"^```")
FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)
KV = re.compile(r'^(\w+): "(.*)"$')
WORD = re.compile(r"[A-Za-z가-힣]{4,}")
# 인용이 이 길이 이하이고 4글자 이상인 낱말이 없으면 hex 지도 글자나 쪽 번호 같은 조각으로 봄
FRAGMENT_MAX = 12

# 상위 폴더 -> 문서 태그 (FAQ 폴더 이름은 build_faq 가 쓰는 pfx 소문자임)
DOC_TAG = {"gh": "gh-rulebook", "labels": "gh-miniature-labels", "ai": "gh-monster-ai",
           "solo": "gh-solo", "fhf": "fh-faq", "g2f": "gh2e-faq", "marks": "gh-mark"}
# ID 앞자리 -> 장 태그 접두어
CHAP = {"GH": "gh", "FHF": "fhf", "G2F": "g2f"}


def yq(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def unq(s):
    return s.replace('\\"', '"').replace("\\\\", "\\")


def quote_text(body):
    for ln in body.split("\n"):
        if ln.startswith("> "):
            t = re.sub(r"\*\*|\[\[([^\]]*)\]\]", r"\1", ln[2:])
            return " ".join(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t).split())
    return None


def describe(body, title):
    t = quote_text(body)
    if t is None:
        t = " ".join(title.split())
    return t if len(t) <= 100 else t[:99].rstrip() + "…"


def role_of(top, fm, body):
    typ = fm.get("type", "")
    if top == "marks" or (typ == "그림" and "![" in body):
        return "asset"
    if typ.endswith("허브") or typ == "색인":
        return "nav"
    if typ in ("정답", "해설"):
        return "answer-key"
    if top == "gh" and typ in ("문단", "표 행"):
        q = quote_text(body) or ""
        if len(q) <= FRAGMENT_MAX and not WORD.search(q):
            return "fragment"
    return None


def make_tags(path, fm, body):
    rel = path.relative_to(ROOT)
    top = rel.parts[0].lower() if len(rel.parts) > 1 else "root"
    tags = [DOC_TAG.get(top, top)]
    m = re.match(r"(GH|FHF|G2F)-(\d+)(?:-(\d+))?", fm.get("id", ""))
    if m:
        tags.append(f"{CHAP[m.group(1)]}-ch{m.group(2)}")
    if fm.get("type"):
        tags.append(fm["type"].replace(" ", "-").replace("·", "-"))
    role = role_of(top, fm, body)
    if role:
        tags += [f"role-{role}", "search-skip"]
    return tags


def convert_links(body, where, index, stats):
    out, in_fence = [], False
    for ln in body.split("\n"):
        if FENCE.match(ln):
            in_fence = not in_fence
        if not in_fence:
            def sub(m):
                tgt = index.get(m.group(1).lower())
                if tgt is None:
                    stats["broken"].append((str(where), m.group(1)))
                    return m.group(0)
                rel = Path(os.path.relpath(tgt, where.parent)).as_posix()
                return f"[{m.group(1)}]({rel})"
            ln = WIKI.sub(sub, ln)
        out.append(ln)
    return "\n".join(out)


def main(apply=None, root=None):
    global ROOT
    if root is None:
        root = next((a for a in sys.argv[1:] if not a.startswith("-")), None)
    if root:
        ROOT = Path(root).resolve()
    if apply is None:
        apply = "--apply" in sys.argv
    sys.stdout.reconfigure(encoding="utf-8")
    files = [p for p in ROOT.rglob("*.md") if ".codegraph" not in p.parts]
    index = {p.stem.lower(): p for p in files}
    stats = {"files": 0, "changed": 0, "links": 0, "broken": [], "nofront": []}
    for p in files:
        text = p.read_text(encoding="utf-8")
        m = FRONT.match(text)
        if not m:
            stats["nofront"].append(str(p))
            continue
        stats["files"] += 1
        fm = {}
        for ln in m.group(1).split("\n"):
            k = KV.match(ln)
            if k:
                fm[k.group(1)] = unq(k.group(2))
        body = text[m.end():]
        new_body = convert_links(body, p, index, stats)
        stats["links"] += len(WIKI.findall(body)) - len(WIKI.findall(new_body))
        front = {k: v for k, v in fm.items() if k not in ("description", "tags", "resource")}
        head = [f"{k}: {yq(v)}" for k, v in front.items() if k != "source"]
        head.append(f"description: {yq(describe(body, fm.get('title', p.stem)))}")
        head.append("tags: [" + ", ".join(make_tags(p, fm, body)) + "]")
        if "source" in fm:
            head.append(f"source: {yq(fm['source'])}")
            head.append(f"resource: {yq(fm['source'])}")
        new = "---\n" + "\n".join(head) + "\n---\n" + new_body
        if new != text:
            stats["changed"] += 1
            if apply:
                p.write_text(new, encoding="utf-8")
    print({k: (v if not isinstance(v, list) else len(v)) for k, v in stats.items()})
    print("깨진 링크 예", stats["broken"][:5], "프론트매터 없음 예", stats["nofront"][:5])


if __name__ == "__main__":
    main()
