---
name: illustration-mengto
description: 손으로 쓴 SVG 스팟 일러스트 14종 스타일의 색인(mengto/skills illustration). 480x360 카드 삽화, 빈 화면·404·온보딩·블로그 헤더·기능 소개용 일러스트를 SVG 로 그려 달라는 요청, 또는 flat·outlined cartoon·bold pop·line interior·gouache·ink sketch·vintage emblem·halftone·one-line·isometric·teal spot·brush 같은 스타일 이름으로 삽화를 요청할 때 쓴다. 다이어그램·차트·아이콘·사진풍 이미지에는 쓰지 않는다.
---

# Illustration (mengto) — 14종 스타일 색인

이 스킬은 색인이다. 그리는 규칙은 `styles/<스타일>/STYLE.md` 에 있다.

## 절차

1. 아래 표에서 스타일 **하나**를 고른다. 한 페이지·한 덱에는 한 스타일만 쓴다. 스타일은 섞이지 않는다.
2. `styles/<스타일>/STYLE.md` 를 끝까지 읽고 그대로 따른다. 다른 스타일의 STYLE.md 는 읽지 않는다.
3. STYLE.md 안의 상대 경로(`scripts/`, `examples/`, `references/craft.md`, `style.json`)는 전부 `styles/<스타일>/` 기준이다. 명령은 그 폴더에서 실행한다.
4. STYLE.md 가 `illustration-<이름>` 스킬을 부르면 `styles/<이름>/` 을 뜻한다.
5. `examples/` 의 카드 3장이 기준 그림이다. 새 카드는 이 3장과 같은 손으로 그린 것처럼 보여야 한다.
6. 예시에서 가져오는 것은 선·색·비례·장식 규칙뿐이다. 예시의 인물(머리 모양·안경·옷 색 조합)과 주인공 소품·구도를 다시 쓰지 않는다. 다 그린 뒤 예시 3장과 나란히 놓고 겹치는 인물이나 구도가 있으면 바꾼다.

## 16:9 삽화 (슬라이드용)

- 스타일 규칙은 480x360 카드 기준이다. 16:9 요청이면 이 한계를 먼저 알린다.
- 그릴 때는 가로 480 단위를 유지하고 높이만 270 으로 한다 (`viewBox="0 0 480 270"`). 선 굵기와 팔레트는 그대로 둔다.
- 렌더는 `node scripts/render.mjs card.svg card.png --zoom 0,0,480,270 --scale 4` (1920x1080).
- `lint.mjs` 는 viewBox 오류 1건을 낸다. 그 1건만 무시하고 나머지 오류는 고친다. `--sheet` 비교는 480x360 칸 고정이라 쓸 수 없다.

## 스타일

| 폴더 (`styles/`) | 쓰는 곳 |
| --- | --- |
| `bold-pop` | A dense cluster of chunky props on solid navy extrusions, with saturated fills textured by navy hatching and dots. |
| `flat` | Slim, long-limbed people with one hero prop. No outlines on big shapes, thin white fold strokes, lavender, indigo, yellow, coral and mint, and floating confetti. |
| `flat-with-black` | Tall people in flat denim, leaf green, sun yellow and tomato, held together by big solid black shapes and one thin ground line. |
| `framed-panel` | A violet panel framed in navy on a pastel card, with bubbles, UI cards and bushes breaking out across the frame. |
| `grainy-gouache` | Cosy animals on hot pink, with soft gradient shading, a fine multiply grain gathered at the edges and a chalky pooled shadow. |
| `halftone-line` | Black open-contour line on warm paper, where every grey is a field of halftone dots. No colour. |
| `ink-sketch` | Googly-eyed critters in tapered brush-pen outlines, with loose marker fills, hatched shadows and stray ink hairs. |
| `isometric-mono` | True-isometric developer workspaces on one bevelled slab, with every face shaded from a single green ramp. |
| `line-interior` | Wide, airy rooms in one thin indigo line around white fills, with flat colour on under 7% of the card. |
| `one-line` | Action figures drawn as one continuous black line, over coral and periwinkle patches knocked out of register. |
| `outlined-cartoon` | Big-headed characters in a warm ink outline weighted 2.5 / 2 / 1.5 px, with huge white eyes, blob hair and "+" sparkle crosses. |
| `teal-spot` | One hero object in an oblique 3/4 view, white with teal sides and a hard deep-teal drop shadow. No people. |
| `two-colour-brush` | Chunky characters in a fat, wobbly black marker line, with a mint second ink slipped off the line and squiggle camo. |
| `vintage-emblem` | Screen-print badges: one hero object on a terracotta sun disc, a splash band and a heavy condensed wordmark. |

## 실행 환경

- `scripts/lint.mjs` 와 스타일별 부품 스크립트는 Node 만 있으면 돈다.
- `scripts/render.mjs` 는 Node 패키지 `playwright-core` 와 Chrome(또는 Chromium)이 필요하다. 없으면 `npm i -g playwright-core` 를 안내한다. 설치는 사용자에게 먼저 묻는다.
- Windows 에서는 `render.mjs` 가 Chrome 경로를 스스로 찾지 못한다. `CHROME_PATH` 를 준다.
  `CHROME_PATH="C:/Program Files/Google/Chrome/Application/chrome.exe" node scripts/render.mjs card.svg card.png`
- STYLE.md 의 `/tmp/...` 작업 폴더는 Bash 셸에서 그대로 쓴다.
- STYLE.md 예시 코드의 `new URL('./card.svg', import.meta.url).pathname` 은 Windows 에서 `/C:/...` 경로를 만들어 실패한다. `fileURLToPath(new URL('./card.svg', import.meta.url))` (`node:url`) 로 바꿔 쓴다.

## 한계

- 카드 크기는 480x360 고정이다. `lint.mjs` 가 이 viewBox 를 강제한다.
- 예시 주제는 디자인·코딩 장면이다. 다른 주제는 STYLE.md 의 인물·소품 규칙을 그대로 적용해 그린다.
- `demo/` 는 넣지 않았다. 스타일 미리보기는 https://github.com/mengto/skills/tree/main/agent-skills/illustration 에 있다.

출처 · https://github.com/mengto/skills (MIT, `LICENSE`), 커밋 93b6c19 2026-11-29. `styles/` 아래는 원본 그대로다.
