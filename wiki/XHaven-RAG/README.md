---
title: "글룸헤이븐·프로스트헤이븐 규칙 원문 원자 그래프"
id: "README"
type: "색인"
description: "규칙서 PDF 4종과 FAQ 마크다운 2종을 원자 노트로 나누고 마크다운 링크로 이은 그래프임. 원문 글자와 그림·마크를 모두 담았으므로 원본 PDF 없이 읽고 검색함."
tags: [root, 색인, role-nav, search-skip]
source: "원자 그래프 뿌리"
resource: "원자 그래프 뿌리"
---
# 글룸헤이븐·프로스트헤이븐 규칙 원문 원자 그래프

> 규칙서 PDF 4종과 FAQ 마크다운 2종을 원자 노트로 나누고 마크다운 링크로 이은 그래프임. 원문 글자와 그림·마크를 모두 담았으므로 원본 PDF 없이 읽고 검색함.

## 출처

- GH 룰북: Gloomhaven Rule Book (Gloomhaven Second Edition). 82쪽. `raw/GH-Rule-Book.pdf`
- 미니어처 라벨: Gloomhaven Miniature Base Labels: Summons and Characters. 1쪽. `raw/Gloomhaven_MiniatureBaseLabels_Summons-and-Characters_EN.pdf`
- 몬스터 AI: Gloomhaven Monster AI (한국어 ver2). 15쪽. `raw/Gloomhaven_Monster_AI_KR_ver2.pdf`
- 1인용 시나리오: 글룸헤이븐 1인용 시나리오책자. 24쪽. `raw/글룸헤이븐_1인용_시나리오책자.pdf`
- 프로스트헤이븐 FAQ: Official FAQ for Frosthaven. https://cephalofairgames.github.io/frosthaven-faq/
- 글룸헤이븐 2판 FAQ: Official FAQ for Gloomhaven (2025) or Second Edition. https://cephalofairgames.github.io/gloomhaven2e-faq/
- 재생성: `raw/` 에 원문을 두고 `python scripts/build_fh_doc_graph.py` 를 실행함 (2026-11-03)

## 구성

- GH 룰북: 허브 97개, 원자 1291개 (그림 134, 문단 932, 표 행 225)
- 미니어처 라벨: 허브 2개, 원자 29개 (항목 29)
- 몬스터 AI: 허브 20개, 원자 101개 (정답 20, 해설 20, 그림 17, 항목 24, 문단 20)
- 1인용 시나리오: 허브 57개, 원자 124개 (그림 18, 문단 106)
- 프로스트헤이븐 FAQ: 허브 71개, 원자 620개 (항목 55, 문단 30, 질의응답 535)
- 글룸헤이븐 2판 FAQ: 허브 61개, 원자 456개 (항목 92, 문단 26, 질의응답 338)
- 마크: 56종 (룰북 Quick Guide 쪽의 아이콘. PNG 한 장과 노트 하나씩이고 본문 원자가 링크)

## 원자 규칙

- 문단 원자는 원문 문단 하나, 표 행 원자는 표 한 행, 그림 원자는 그림과 그 그림 PNG 임.
- 마크는 룰북 Quick Guide 쪽에 실린 아이콘 56종뿐이고 이름과 구분과 참조 쪽은 그 쪽의 글자임. 한국어 이름은 `raw/icon_names_ko.json` 에서 읽어 노트의 ko 와 ICON-INDEX 에 적음. 그 쪽에 없는 그림(초상, 토큰, 쪽 바탕 따위)은 마크가 아님.
- FAQ 원자는 질의응답 한 벌(Q) 또는 목록의 최상위 항목 하나(I) 또는 문단 하나(P) 임.
- 인용(> 줄)은 원문 글자 그대로임. 문단 속 아이콘 자리만 콜아웃 글자({a}, {d} 따위), Quick Guide 아이콘 이름({move}, {attack} 따위), 이름을 모르는 아이콘({icon}) 으로 표시함. 원문 쪽 번호는 각 원자의 "원문 N쪽" 임.

## ID 규칙

- GH-3-2: 룰북 3.2절 허브. GH-3-2-P05: 그 절의 다섯째 문단. T 는 표 행, F 는 그림. 문단 속으로 합친 콜아웃 글자 조각의 번호는 비워 둠(P05 다음이 P07 일 수 있음)
- GHL-<묶음>-L07: 미니어처 밑판 라벨 일곱째. GAI-<문제>-A01: 몬스터 AI 정답
- GSO-<시나리오>-P03: 1인용 시나리오 문단. GSO-TOC-<쪽>: 시나리오 차례의 점선 줄 hub
- FHF-3-2-Q04: 프로스트헤이븐 FAQ 질의응답. G2F-1-...: 글룸헤이븐 2판 FAQ
- ICON-<이름>: 마크 노트. 이름은 Quick Guide 쪽의 아이콘 이름을 소문자로 적은 것

## 태그

- 문서 태그: gh-rulebook, gh-miniature-labels, gh-monster-ai, gh-solo, fh-faq, gh2e-faq, gh-mark
- 장 태그(gh-ch3, fhf-ch8 처럼 ID 앞자리의 장 번호)와 유형 태그(문단, 표-행, 그림, 질의응답 등)
- 검색 근거가 아닌 노트는 역할 태그와 search-skip 이 함께 붙음. 검색 index 를 만들 때 search-skip 노트를 빼면 됨
- role-nav: README, 색인, hub. role-asset: 마크 노트와 그림 노트. role-answer-key: 몬스터 AI 문제의 정답과 해설
- role-fragment: 인용이 12자 이하이고 4글자 이상인 낱말이 없는 조각(hex 지도의 글자, 쪽 번호 따위)

## codegraph 사용

이 폴더를 루트로 색인함. 루트의 .codegraphignore 가 마크다운만 남기므로 코드 노드가 0개가 되어 문서 링크 그래프(doc 노드와 doc_link 연결선)가 자동으로 만들어짐.

1. 색인: `CODEGRAPH_NO_WATCH=1 codegraph init "<이 폴더>" --with-docs`
2. 검색: `CODEGRAPH_NO_WATCH=1 codegraph docs "<질의>" -p "<이 폴더>" --json --limit 5 --no-sync`. 그래프를 다시 만든 뒤 첫 검색에서만 `--no-sync` 를 뺌
3. 이웃 노트: `codegraph backlinks <노트 이름> -p "<이 폴더>"`
4. 한국어 질의: `python D:\Fork\KIT\tools\doc-graph\ko_en_query_expand.py -p "<이 폴더>" "<질의>"`. 룰북과 FAQ 원문이 영어라 한글만 있는 질의는 못 찾는 경우가 많아 한영 용어집으로 영어 용어를 붙여 줌. 용어집(`D:\Fork\KIT\tools\doc-graph\glossary-ko-en.json`)은 지금 네트워크 장비 용어라 글룸헤이븐 용어(예: 원소, 상태이상, 시나리오, 개인임무)를 더해야 함. 정책은 KIT `references/DOC_GRAPH_POLICY.md`

## 색인

- [FHF-INDEX](fhf/hubs/FHF-INDEX.md) 프로스트헤이븐 FAQ 색인
- [G2F-INDEX](g2f/hubs/G2F-INDEX.md) 글룸헤이븐 2판 FAQ 색인
- [ICON-INDEX](marks/ICON-INDEX.md) 룰북 아이콘(마크) 색인

## GH 룰북 장

- [GH-APX-Table_of_Contents_Table_of_Contents](gh/hubs/GH-APX-Table_of_Contents_Table_of_Contents.md) Table of Contents
- [GH-APX-Play_Overview_Play_Overview](gh/hubs/GH-APX-Play_Overview_Play_Overview.md) Play Overview
- [GH-APX-Scenario_Setup_Scenario_Setup](gh/hubs/GH-APX-Scenario_Setup_Scenario_Setup.md) Scenario Setup
- [GH-APX-Round_Overview_Round_Overview](gh/hubs/GH-APX-Round_Overview_Round_Overview.md) Round Overview
- [GH-APX-Finishing_a_Scenario_Finishing_a_Scenario](gh/hubs/GH-APX-Finishing_a_Scenario_Finishing_a_Scenario.md) Finishing a Scenario
- [GH-APX-Special_Scenario_Rulesb_Special_Scenario_Rules](gh/hubs/GH-APX-Special_Scenario_Rulesb_Special_Scenario_Rules.md) Special Scenario Rules
- [GH-APX-Campaign_Overview_Campaign_Overview](gh/hubs/GH-APX-Campaign_Overview_Campaign_Overview.md) Campaign Overview
- [GH-APX-Playing_a_Campaign_Playing_a_Campaign](gh/hubs/GH-APX-Playing_a_Campaign_Playing_a_Campaign.md) Playing a Campaign
- [GH-APX-Special_Conditions_for_Openi_Special_Conditions_for_Opening_Envelopes](gh/hubs/GH-APX-Special_Conditions_for_Openi_Special_Conditions_for_Opening_Envelopes.md) Special Conditions for Opening Envelopes
- [GH-APX-Game_Variant_Reduced_Randomn_Game_Variant_Reduced_Randomness](gh/hubs/GH-APX-Game_Variant_Reduced_Randomn_Game_Variant_Reduced_Randomness.md) Game Variant: Reduced Randomness
- [GH-APX-Game_Variant_Permanent_Death_Game_Variant_Permanent_Death](gh/hubs/GH-APX-Game_Variant_Permanent_Death_Game_Variant_Permanent_Death.md) Game Variant: Permanent Death
- [GH-APX-Game_Variant_Random_Dungeon_Game_Variant_Random_Dungeon_Deck](gh/hubs/GH-APX-Game_Variant_Random_Dungeon_Game_Variant_Random_Dungeon_Deck.md) Game Variant: Random Dungeon Deck
- [GH-APX-Credits_Credits](gh/hubs/GH-APX-Credits_Credits.md) Credits
- [GH-APX-Quick_Guide_Quick_Guide](gh/hubs/GH-APX-Quick_Guide_Quick_Guide.md) Quick Guide
- [GH-APX-Gloomhaven_Official_FAQ_Non_Gloomhaven_Official_FAQ_Non_Spoiler](gh/hubs/GH-APX-Gloomhaven_Official_FAQ_Non_Gloomhaven_Official_FAQ_Non_Spoiler.md) Gloomhaven Official FAQ (Non-Spoiler)
