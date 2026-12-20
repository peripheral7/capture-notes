# capture-notes — 스크린샷을 옵시디언 지식 카드로

휴대폰 스크린샷을 읽어 옵시디언 보관함에 카드 노트로 쌓는다.

## 쓰는 법

1. 스크린샷을 `Documents\Obsidian\📥받는 곳\스크린샷` 에 넣는다.
2. 아래 명령을 돌린다.

```powershell
python $HOME\Documents\capture-notes\capture.py run --write-model sonnet
```

- `--write-model haiku | sonnet | opus` — 카드 쓰는 모델(기본 haiku).
- `--test-out <폴더>` — 시험. 그 폴더에 카드만 쓰고 사진은 옮기지 않는다.
- `--limit N` — 앞에서 N장만.
- `python capture.py index` — 색인만 다시 만든다.

## 하는 일

| 단계 | 무엇을 | 비용 |
|---|---|---|
| 거르기 | 영상 · 카메라 사진 · 이미 처리한 파일을 건너뛴다 | 없음 |
| 분류 | 작은 그림으로 종류 · 주제 · 민감 여부 · 같은 게시물 묶음을 가른다(Haiku) | 10장 1~2원 |
| 카드 쓰기 | 줄인 사진을 읽어 제목 · 핵심 · 도구 · 원문 · 복습 질문을 쓴다 | Haiku 10장 약 10원, Sonnet 약 215원 |
| 보강 | 화면에 GitHub 주소가 있으면 공개 저장소 설명 · 별 수 · 라이선스를 받아 온다 | 없음 |
| 쌓기 | 카드는 `📑Resources\스크린샷 지식\<주제>\`, 원본은 `📑Resources\attachments\스크린샷\` | 없음 |

- 민감한 사진(본인 계정 화면 · 계좌 · 개인 대화)은 카드를 만들지 않고 `📥받는 곳\보류` 로 옮긴다.
- `📑Resources\스크린샷 지식\_색인.md` 는 실행할 때마다 다시 만든다. 프로젝트에서 참고할 때는 이 파일부터 읽는다.
- 처리한 파일 기록은 `processed.json`, 쓴 토큰은 `usage.csv` 에 남는다.

## 준비

- 파이썬 패키지: `pip install anthropic pillow`
- API 로그인: `& "$HOME\bin\ant.exe" auth login` (만료되면 다시 실행)

## 아직 없는 것

- 영상(`📥받는 곳\영상`) — 장면 뽑기 + 음성 받아쓰기 단계를 더해야 한다.
- HEIC 사진.
- 복습 질문을 Anki 카드로 보내기.

## 싸게 훑기와 확인 화면

카드를 다 만들지 않고 한 줄 요약 · 지침 후보만 뽑는 길이다(10장 약 6원, Haiku).

```powershell
python $HOME\Documents\capture-notes\capture.py digest
```

- 훑은 사진은 `📥받는 곳\훑은 것` 으로 옮겨지고, 결과는 `digest.jsonl` 에 쌓인다. 같은 사진을 또 넣으면 지운다.
- `run --sort-only` 는 분류만 해서 강의자료 · 내 앱 캡처 · 일반 사진 · 기타를 `📥받는 곳\갈라 둔 것` 으로 가른다.

확인 화면은 두 가지로 연다.

```powershell
python $HOME\Documents\capture-notes\capture.py review
```

- 위 명령은 브라우저를 열고, 고른 것을 `decisions.json` 에 바로 저장한다.
- `review --build-only` 뒤 `review\index.html` 을 직접 열어도 된다. 이때는 브라우저에 저장되고 「정한 것 내보내기」로 파일을 받는다.
- `curated.json` 은 항목별 분류 의견(넣을 곳 · 이유)이다. 제목 앞부분으로 맞춘다.
