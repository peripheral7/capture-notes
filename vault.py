# -*- coding: utf-8 -*-
"""옵시디언 보관함 정리 도우미. 기존 노트는 고치거나 옮기지 않고, 목록과 허브 노트만 새로 쓴다.

python vault.py lists   옮길 목록 · 짧은 노트 · 태그 · 큰 파일 목록
python vault.py hubs    떠 있는 노트를 주제 허브로 묶기(API)
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from capture import VAULT, Meter, ask_json, safe_name

OUT = VAULT / "📑Resources" / "보관함 정리"
HUBS = VAULT / "📑Resources" / "주제 허브"
SKIP = (".obsidian", ".smart-env", ".trash", "📥받는 곳", "보관함 정리", "주제 허브", "스크린샷 지식")
PRIVATE = ("🐣Area of Responsibility",)  # API 로 보내지 않는 곳
LINK = re.compile(r"\[\[([^\]|#]+)")
TAG = re.compile(r"(?<![\w/#])#([A-Za-z가-힣][\w가-힣/-]*)")
NOTE = "vault.py 가 다시 만드는 파일이다."

# Vault 아래 폴더가 갈 곳 — 학기는 보관, 주제는 자료
MOVES = {
    "22": "📦Archive/학기/22", "23-1": "📦Archive/학기/23-1", "23-1 여름방학": "📦Archive/학기/23-1 여름방학",
    "23-2": "📦Archive/학기/23-2", "24 겨울방학": "📦Archive/학기/24 겨울방학", "24-1": "📦Archive/학기/24-1",
    "25": "📦Archive/학기/25", "ECON II": "📦Archive/학기/ECON II", "대학생활": "📦Archive/학기/대학생활",
    "KTG 운영": "📦Archive/KTG/운영", "KTG 칼럼": "📦Archive/KTG/칼럼",
    "Books, 책": "📑Resources/책", "국제관계 칼럼": "📑Resources/국제정치/칼럼", "국제정치, 국제관계, IR": "📑Resources/국제정치",
    "라이프스타일, 로컬, 골목길": "📑Resources/라이프스타일 · 로컬", "생산성 Productivity": "📑Resources/생산성",
    "예술, ART": "📑Resources/예술", "정치": "📑Resources/정치",
    "건강, 헬스, 운동, Health": "🐣Area of Responsibility/Healthcare, 건강",
}
OLD_PROJECTS = {"24 여름방학": "📦Archive/프로젝트/24 여름방학", "25 군대에서 취업준비": "📦Archive/프로젝트/25 군대에서 취업준비"}


def notes() -> list[Path]:
    out = []
    for dp, _, fn in os.walk(VAULT):
        if any(s in dp for s in SKIP):
            continue
        out += [Path(dp) / f for f in fn if f.endswith(".md")]
    return out


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="ignore")


def count(folder: Path) -> int:
    return sum(1 for _ in folder.rglob("*.md")) if folder.exists() else 0


def lists(args=None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    all_notes = notes()
    rel = lambda p: p.relative_to(VAULT).as_posix()

    # 1) 옮길 목록
    rows = ["# 옮길 목록", "", NOTE + " 아직 아무것도 옮기지 않았다.", "",
            "옵시디언 안에서 폴더를 끌어 옮기면 링크가 같이 고쳐진다. 탐색기에서 옮기면 경로로 적은 링크가 끊긴다.", "",
            "| 지금 | 갈 곳 | 노트 | 이유 |", "|---|---|---|---|"]
    for src, dst in MOVES.items():
        n = count(VAULT / "Vault" / src)
        if n:
            why = "지난 학기 · 끝난 활동" if "Archive" in dst else "같은 주제 폴더와 합침" if "Area" in dst else "주제 자료"
            rows.append(f"| Vault/{src} | {dst} | {n} | {why} |")
    for src, dst in OLD_PROJECTS.items():
        n = count(VAULT / "✨Project, 프로젝트" / src)
        if n:
            rows.append(f"| ✨Project, 프로젝트/{src} | {dst} | {n} | 끝난 프로젝트 |")
    loose = [p for p in all_notes if p.parent == VAULT]
    for p in loose:
        dst = "✨Project, 프로젝트/논문" if re.match(r"\d\d_|신도시", p.name) else "🐣Area of Responsibility/기록" if "자기소개서" in p.name else "📑Resources/책" if "독서" in p.name else "📑Resources/사업 참고"
        rows.append(f"| {p.name} | {dst} | 1 | 맨 위에 떠 있음 |")
    rows += ["", "옮긴 뒤 비는 `Vault` 폴더와 그 안의 `.obsidian`(옛 설정)은 지워도 된다. 지우기 전에 한 번 확인한다."]
    (OUT / "옮길 목록.md").write_text("\n".join(rows) + "\n", encoding="utf-8")

    # 2) 짧은 노트
    short = sorted(((len(read(p).strip()), p) for p in all_notes), key=lambda x: x[0])
    short = [(n, p) for n, p in short if n < 300]
    by = collections.defaultdict(list)
    for n, p in short:
        by[rel(p.parent)].append((n, p))
    rows = ["# 짧은 노트", "", NOTE, "", f"300자 미만 {len(short)}개. 폴더별로 적다. 0자는 빈 노트다.", ""]
    for folder, items in sorted(by.items(), key=lambda x: -len(x[1])):
        rows += [f"## {folder} ({len(items)})", ""] + [f"- [[{p.stem}]] {n}자" for n, p in items] + [""]
    (OUT / "짧은 노트.md").write_text("\n".join(rows), encoding="utf-8")

    # 3) 태그
    tags = collections.Counter()
    for p in all_notes:
        tags.update(TAG.findall(re.sub(r"```.*?```", "", read(p), flags=re.S)))
    once = sum(1 for v in tags.values() if v == 1)
    rows = ["# 태그", "", NOTE, "", f"종류 {len(tags)}가지, 한 번만 쓴 것 {once}가지.", "",
            "주제는 폴더와 링크로 찾고, 태그는 노트의 종류만 나타내는 쪽을 권한다: `책` `강의` `사람` `도구` `아이디어` `인용` `칼럼` `기록`.",
            "합치기는 Tag Wrangler(이미 깔림)에서 태그를 오른쪽 눌러 이름을 바꾸면 된다.", "", "| 태그 | 쓴 횟수 |", "|---|---|"]
    rows += [f"| {t} | {n} |" for t, n in tags.most_common(60)]
    (OUT / "태그.md").write_text("\n".join(rows) + "\n", encoding="utf-8")

    # 4) 큰 파일
    big = []
    for dp, _, fn in os.walk(VAULT):
        if ".obsidian" in dp or ".smart-env" in dp:
            continue
        big += [(os.path.getsize(Path(dp) / f), Path(dp) / f) for f in fn if not f.endswith(".md")]
    big.sort(reverse=True, key=lambda x: x[0])
    by_dir = collections.Counter()
    for size, p in big:
        by_dir["/".join(rel(p).split("/")[:2])] += size
    rows = ["# 큰 파일", "", NOTE, "", f"노트가 아닌 파일 {len(big)}개, 모두 {sum(s for s, _ in big) / 1e9:.1f}GB.", "", "| 폴더 | 크기 |", "|---|---|"]
    rows += [f"| {d} | {s / 1e6:,.0f}MB |" for d, s in by_dir.most_common(12)]
    rows += ["", "## 가장 큰 30개", ""] + [f"- {s / 1e6:,.0f}MB — {rel(p)}" for s, p in big[:30]]
    (OUT / "큰 파일.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("목록 4장:", OUT)
    print(f"  옮길 폴더 {len(MOVES) + len(OLD_PROJECTS)}개 · 떠 있는 노트 {len(loose)} · 짧은 노트 {len(short)} · 태그 {len(tags)} · 큰 파일 {sum(s for s, _ in big) / 1e9:.1f}GB")


def orphans() -> list[Path]:
    all_notes = notes()
    out = {p: {x.strip().split("/")[-1] for x in LINK.findall(read(p))} for p in all_notes}
    inn = collections.Counter(x for s in out.values() for x in s)
    return [p for p, s in out.items() if not s and inn[p.stem] == 0 and not any(x in str(p) for x in PRIVATE)]


def hubs(args=None) -> None:
    """떠 있는 노트를 주제로 묶어 허브 노트를 만든다. 제목과 앞 80자만 보낸다."""
    items = orphans()
    line = lambda i, p: f"{i}\t{p.parent.name} / {p.stem} — {re.sub(r'\\s+', ' ', re.sub(r'^---.*?---', '', read(p), flags=re.S))[:80]}"
    client = anthropic.Anthropic(max_retries=8)
    meter = Meter()
    sample = "\n".join(line(i, p) for i, p in enumerate(items[:: max(1, len(items) // 300)]))
    topics, usage = ask_json(client, "sonnet", "개인 노트 목록을 보고, 이 노트들을 묶을 주제 이름 15~20개를 정한다. 짧은 한국어 명사구. 서로 겹치지 않게. "
                             "어디에도 안 맞는 것을 위한 '기타' 는 넣지 않는다(따로 둔다).", [{"type": "text", "text": sample}],
                             {"type": "object", "properties": {"topics": {"type": "array", "items": {"type": "string"}}}, "required": ["topics"], "additionalProperties": False}, 2000, "low")
    meter.add("주제 정하기", "sonnet", usage)
    names = topics["topics"] + ["기타"]
    schema = {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {
        "i": {"type": "integer"}, "t": {"type": "string", "enum": names}}, "required": ["i", "t"], "additionalProperties": False}}},
        "required": ["items"], "additionalProperties": False}
    groups = collections.defaultdict(list)

    def one(start: int):
        chunk = items[start:start + 100]
        try:
            data, usage = ask_json(client, "haiku", "노트마다 가장 맞는 주제 하나를 고른다. 맞는 것이 없으면 '기타'. 모든 번호에 답한다.",
                                   [{"type": "text", "text": "\n".join(line(i, p) for i, p in enumerate(chunk))}], schema, 6000, "low")
        except (anthropic.APIError, RuntimeError, json.JSONDecodeError) as e:
            print("  실패:", str(e)[:80])
            return chunk, []
        meter.add("노트 가르기", "haiku", usage)
        return chunk, data["items"]

    with ThreadPoolExecutor(4) as pool:
        for chunk, res in pool.map(one, range(0, len(items), 100)):
            for it in res:
                if 0 <= it["i"] < len(chunk):
                    groups[it["t"]].append(chunk[it["i"]])
    HUBS.mkdir(parents=True, exist_ok=True)
    index = ["# 주제 허브", "", NOTE + " 어디와도 링크로 이어지지 않던 노트를 주제별로 모았다.", ""]
    for name in names:
        ps = sorted(groups.get(name, []), key=lambda p: p.stem)
        if not ps:
            continue
        f = HUBS / f"허브 - {safe_name(name)}.md"
        f.write_text("\n".join([f"# {name}", "", NOTE, ""] + [f"- [[{p.stem}]] · {p.parent.name}" for p in ps]) + "\n", encoding="utf-8")
        index.append(f"- [[{f.stem}]] {len(ps)}개")
    (HUBS / "_주제 허브.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    meter.save(0)
    print(f"떠 있던 노트 {len(items)}개 → 허브 {len([n for n in names if groups.get(n)])}장")
    print({n: len(groups[n]) for n in names if groups.get(n)})
    print(meter.report(0))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"lists": lists, "hubs": hubs}[sys.argv[1] if len(sys.argv) > 1 else "lists"]()
