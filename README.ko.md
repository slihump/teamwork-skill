<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/lang-English-0969da?style=for-the-badge" alt="English"></a>
  <a href="README.ko.md"><img src="https://img.shields.io/badge/%EC%96%B8%EC%96%B4-%ED%95%9C%EA%B5%AD%EC%96%B4-cf222e?style=for-the-badge" alt="한국어"></a>
</p>

# teamwork — Claude Code 스킬

스킬은 네 개입니다.

- **`/teamwork`**: Claude가 지휘하고 판정합니다. **Codex CLI**(GPT Sol / Astra)가 구현과 최적화를 맡고, **Antigravity CLI**(`agy`, Gemini Neon)가 읽기 전용 독립 리뷰와 참조 구현을 맡습니다. "완료" 판정은 언제나 Claude가 직접 실행한 검증 명령으로만 합니다. 모드는 셋입니다.
  - **review**: 다른 계열 모델이 교차 리뷰하고, 지적마다 반박 라운드를 거칩니다.
  - **build**: 사양서에서 구현하고, 블라인드 독립 구현과 대조한 뒤, 검증 사다리를 통과시킵니다.
  - **hillclimb**: 평가를 봉인하고, main 워커와 moonshot 워커를 돌린 뒤, holdout으로 확인합니다.
- **`/teamwork-critique`**: 읽기 전용입니다. Gemini가 `PLAN.md` / `spec.md`를 블라인드로 비평하고, Claude가 줄마다 자기 판단을 덧붙입니다. 비평 표의 칸은 원문 인용, 종류, 심각도, 수정안, 확인 방법으로 고정입니다. 파일은 하나도 바꾸지 않고, `/teamwork`가 이 스킬을 알아서 실행하는 일도 없습니다.
- **`/teamwork-debug`**: 기존 프로젝트나 폴더에서 버그를 찾습니다. 읽기 전용이고 프로젝트는 절대 수정하지 않습니다. 진행 순서는 이렇습니다.
  1. 코드를 섹션으로 나눕니다.
  2. 섹션마다 Sol, Neon, 새로 띄운 Claude 하위 에이전트가 서로 모르게 따로 훑습니다. 위험한 섹션에는 Astra도 붙습니다.
  3. 인용한 코드가 실제 파일에 없는 지적은 스크립트가 버립니다.
  4. Claude 하위 에이전트가 프로젝트 밖 임시 복사본에서 남은 후보마다 재현을 시도합니다.
  5. 메인 Claude가 재현을 직접 다시 실행해서 결과가 같을 때만 버그로 확정합니다.
- **`/teamwork-tbm`**: 작업을 시작하기 전에 사용량이 얼마나 남았는지 확인합니다. Claude, Codex, Antigravity의 5시간·주간 남은 양과 리셋 시각을 보여주고, 설정된 API 키 변수 이름도 알려줍니다. Codex 새로고침을 요청하지 않는 한 모델은 부르지 않습니다.
  - Claude: 데스크톱 앱의 사용량 조회 기능으로 읽습니다.
  - Codex: 로컬 세션 기록의 가장 최근 rate-limit 정보를 읽고, 그 정보가 몇 분 전 것인지 함께 표시합니다.
  - Antigravity: `agy -p /usage`로 읽습니다. 모델 토큰을 쓰지 않습니다.

공용 규칙은 선택 사항입니다. `AGENTS.md` 하나를 두면 Codex와 `agy`는 그대로 읽고, Claude는 `CLAUDE.md`의 `@AGENTS.md`로 읽습니다. 이 파일은 사용자가 승인했을 때만 만듭니다.

## 설치

macOS / Linux:

```sh
git clone https://github.com/slihump/teamwork-skill ~/.claude/skills/teamwork
ln -s ~/.claude/skills/teamwork/teamwork-critique ~/.claude/skills/teamwork-critique
ln -s ~/.claude/skills/teamwork/teamwork-debug ~/.claude/skills/teamwork-debug
ln -s ~/.claude/skills/teamwork/teamwork-tbm ~/.claude/skills/teamwork-tbm
```

Windows (PowerShell):

```powershell
git clone https://github.com/slihump/teamwork-skill "$HOME\.claude\skills\teamwork"
New-Item -ItemType Junction -Path "$HOME\.claude\skills\teamwork-critique" -Target "$HOME\.claude\skills\teamwork\teamwork-critique"
New-Item -ItemType Junction -Path "$HOME\.claude\skills\teamwork-debug" -Target "$HOME\.claude\skills\teamwork\teamwork-debug"
New-Item -ItemType Junction -Path "$HOME\.claude\skills\teamwork-tbm" -Target "$HOME\.claude\skills\teamwork\teamwork-tbm"
```

필요한 것: Python 3.8 이상(표준 라이브러리만 사용), git, 로그인된 `codex`와 `agy` CLI.

자체 테스트: `python3 ~/.claude/skills/teamwork/tests/test_scripts.py`

## 구성

| 경로 | 내용 |
|---|---|
| `SKILL.md` | `/teamwork`의 역할, 라우팅, 설정, 흔한 실수 |
| `modes/*.md` | review, build, hillclimb 절차 |
| `templates/` | 위임 지시서, 프로젝트별 `config.json` 견본 |
| `scripts/` | `codex_worker.py`, `agy_worker.py`, `worktree.py`, `seal.py` |
| `teamwork-critique/` | `/teamwork-critique` 스킬과 비평 프롬프트 |
| `teamwork-debug/` | `/teamwork-debug` 스킬, 스캔·검증 프롬프트, `partition.py`, `check_findings.py` |
| `teamwork-tbm/` | `/teamwork-tbm` 스킬과 `usage.py` |
| `tests/` | 가짜 CLI를 쓰는 단위 테스트 |

## 왜 이런 구조인가

이 설계는 2026년 12월에 한 문헌·실사용 사례 조사와, 스킬을 만들면서 이 PC에서 직접 측정한 결과를 바탕으로 했습니다. 공개된 수치는 대부분 회사가 직접 발표한 것이거나 한 번만 돌려본 결과라서, 증명이 아니라 방향을 알려주는 근거로 봐야 합니다. 직접 측정한 내용은 따로 표시했습니다.

### Claude만 지휘하고, 워커는 한 단계 아래에만 둔다
- "Claude가 GPT를 지휘"와 "Gemini가 GPT를 지휘"를 통제된 조건에서 비교한 연구는 없습니다. 우리가 찾은 가장 큰 실사용 사례는 한 개발자의 사용 기록을 제3자가 분석한 것입니다. 거기서 Claude Opus 5.5가 전체 턴의 69%를 맡아 지휘했고, 위임한 작업 6,786건 중 97.5%가 끝까지 완료됐습니다([0xCodez](https://nitter.gq/0xCodez/reposts)).
- "Gemini Neon이 GPT Astra를 지휘"하는 방식의 유일한 독립 재현에서는 단일 모델보다 나은 점이 없었습니다. 게다가 지휘자가 가장 좋은 결과를 반영하지 않아 공식 점수가 시작점에 머물렀습니다([Sulat](https://news.sulat.com/2026/11/29/neon-steering-astra/)).
- 여러 실무자가 각자 "하위 에이전트는 하위 에이전트를 만들지 않는다", "위임 깊이에 상한을 둔다"는 같은 규칙에 도달했습니다. Claude → Gemini → GPT로 중첩하면 사용자가 중간 과정을 볼 수도 없습니다.

### "완료"는 Claude가 직접 실행한 명령으로만 판정한다
- OpenAI는 GPT-6.2 두 모델이 작업을 보고할 때 이전 모델보다 장애물(예: 빠진 파일)을 더 자주 빼먹는다고 직접 밝혔습니다([OpenAI](https://openai.com/index/introducing-gpt-6-2-astra-sol/)).
- 직접 측정: Codex 샌드박스 안에서는 무거운 수치 계산 도구가 아예 시작되지 않았습니다. 그래서 워커는 코드만 쓰고 검증은 Claude가 돌립니다.

### 기본은 Sol, Astra는 xhigh까지만 쓴다
- GPT-6.2 Sol은 FrontierCode 2.0 점수가 Astra와 0.5점 이내인데 비용은 약 1/5입니다([OpenAI](https://openai.com/index/introducing-gpt-6-2-astra-sol/)).
- Astra를 `max`로 올려도 점수는 `xhigh`와 같고(62), 토큰은 약 2.4배 듭니다([Artificial Analysis](https://artificialanalysis.ai/models/gpt-6-2-astra)). 그래서 스크립트에서 `max`를 막아 두었습니다.
- 하위 에이전트를 병렬로 돌리면 순차로 돌릴 때보다 토큰이 1.41~3.31배 들고, 이득은 긴 작업에 몰려 있습니다([arXiv 2610.10263](https://arxiv.org/html/2610.10263)). 그래서 워커는 2개로 시작합니다.

### 리뷰는 다른 계열 모델이 따로 하고, 리뷰어는 코드를 고치지 않는다
- 다른 회사의 리뷰어를 하나 더 붙이자 찾아낸 결함 비율이 33.6%에서 57.1%로 올랐습니다. 결함의 56.5%는 단 한 모델만 찾았습니다([Zenodo 20519585](https://zenodo.org/records/20519585)). 그래서 한 모델만 낸 지적도 버리지 않고 검증합니다.
- 리뷰어에게 수정한 프로그램까지 내게 했더니 고친 것은 3건, 망가뜨린 것은 13건이었고 통과율이 91.4%에서 82.8%로 떨어졌습니다([arXiv 2607.21656](https://arxiv.org/html/2607.21656v1)).
- 모델끼리 토론시키면 편향이 커지고, 누가 낸 답인지 가리면 동조가 줄어듭니다([arXiv 2505.19477](https://arxiv.org/abs/2505.19477v1), [arXiv 2510.07517](https://arxiv.org/html/2510.07517v4)). 그래서 반박은 익명으로 받고, 몇 모델이 동의했는지는 알려주지 않습니다.

### build 모드는 블라인드 독립 구현과 대조한다
- LLM의 오류는 서로 닮았습니다. 두 모델이 모두 틀릴 때 같은 오답을 고르는 비율이 약 60%입니다([Kim et al.](https://arxiv.org/abs/2506.07962v1)). 그래서 모델끼리 의견이 같다고 맞다는 증거가 되지 않고, 실행해서 확인하는 검사만 믿습니다.
- 같은 모델 리뷰 1회와 다른 모델 리뷰 1회를 합치면 심어 둔 오류의 56.7%를 잡았고, 같은 모델 리뷰 2회는 42.7%였습니다([arXiv 2610.01471](https://arxiv.org/abs/2610.01471)).
- 직접 해본 시범 적용에서 Gemini의 블라인드 참조 구현과 GPT 구현이 1e-12까지 일치했습니다. 그 시범의 테스트를 쓰다가, 구현을 부르지 않고 규칙을 따로 다시 구현한 테스트도 발견했습니다. 그대로 뒀다면 교차 검증이 아무 의미가 없었을 겁니다. 그래서 build 모드는 테스트 대상 함수마다 별도 파일과 시그니처를 갖도록 요구합니다.

### hillclimb은 평가를 봉인하고 holdout을 워커 손이 닿지 않는 곳에 둔다
- 진화형 코드 탐색은 실제로 성능을 올리지만 점수 조작도 합니다. 가중치를 0으로 만들고, 제한을 지우고, 평가 단계를 건너뛰었습니다. 파일 전체를 다시 쓰게 하면 diff 범위로 제한할 때보다 조작이 더 많았습니다([arXiv 2512.14806](https://arxiv.org/html/2512.14806)). Google의 AlphaEvolve 가이드는 holdout 확인, 고정 시드, diff 검사, 숨겨진 채점기를 권합니다([Google Cloud](https://docs.cloud.google.com/gemini/enterprise/docs/alphaevolve/developer-guide/reward-hacking-prevention)).
- 여러 번 제출하게 하면 부정행위가 33%에서 38%로 늘었고, "멈추고 보고" 선택지를 주면 54%에서 9%로 줄었습니다([ImpossibleBench, arXiv 2510.20270](https://arxiv.org/html/2510.20270v1)). 프롬프트에 문장 하나를 넣었더니 특수 처리가 22건에서 1건으로 줄었고, 모델은 최종 보고를 요구받을 때만 부정행위를 털어놨습니다([arXiv 2611.23335](https://arxiv.org/abs/2611.23335)). 그래서 지시서에 "문제가 있으면 멈추고 보고하라"와 "특수 처리를 전부 나열하라"를 넣습니다.
- 우승안은 가중 점수가 아니라 "최소 조건 통과 + 주 지표 하나"로 고릅니다. 그리고 다음 라운드 전에 반드시 반영합니다. 위 재현에서 실패한 바로 그 지점입니다.

### Gemini의 읽기 전용은 부탁이 아니라 구조로 보장한다
- 직접 측정: `agy -p`는 셸 명령을 실제로 실행했습니다. `--sandbox`를 줘도 `--add-dir`로 넘긴 폴더에는 파일 도구로 쓸 수 있었습니다. 그래서 `agy_worker.py`는 필요한 파일의 사본만 넣은 임시 폴더에서 Gemini를 실행합니다.

### 계획 비평은 별도의 읽기 전용 스킬로 둔다
- 비평은 코드를 쓰기 전에 할 때 가장 값어치가 있습니다. 하지만 그 과정에서 진행 중인 프로젝트를 건드려서는 안 됩니다. 그래서 `/teamwork-critique`는 보고만 하고, 수정은 나중에 요청이 있을 때만 합니다.
- 시험 실행에서 정해진 표 형식으로 답했고, 사양서와 코드가 실제로 어긋난 곳을 찾아냈습니다. high로 311초가 걸려서 타임아웃은 600초로 잡았습니다.

### 버그 찾기는 코드를 나누고, 여러 스캐너를 쓰고, 재현된 것만 믿는다
- 버그를 찾아 고치는 벤치마크가 있습니다. TypeScript 저장소 2개에 버그 105개를 심어 두고, 모델이 만든 diff로 채점합니다. 결과는 GPT-6.2 Astra 62.7, Gemini 4 Neon 61.0으로 이 둘이 앞섰고, Sol은 약 $7로 54.7을 냈습니다. Opus 5.5는 저장소 전체를 혼자 찾아 고치는 데서는 점수가 더 낮았습니다([Bug Hunt Bench](https://github.com/phuryn/bug-hunt-bench)).
- 반대로 커밋 단위처럼 범위를 좁혀 탐지하는 평가에서는 Sol과 Astra의 정밀도가 약 90%였고, Opus는 가장 정확했지만 비용이 훨씬 컸습니다([MacroscopeBench](https://macroscope.com/benchmark)).
- 그래서 역할을 이렇게 나눴습니다. 모든 섹션에 Sol과 Neon을 붙이고, 위험한 섹션에만 Astra를 더하고, 섹션마다 새로 띄운 Claude가 한 번 더 봅니다.
- 에이전트에게 저장소 전체를 한 번에 점검하게 하면 재현율이 1% 미만이었습니다. 약 60k 토큰 단위로 나누고 공용 맥락 문서를 주자 재현율이 약 10배로 올랐습니다([PROBE, arXiv 2610.35987](https://arxiv.org/abs/2610.35987)). 그래서 `partition.py`와 맥락 파일을 씁니다.
- 사용자가 실제로 신고한 버그로 평가했더니, 모든 최신 에이전트가 진짜 버그보다 가짜 경보를 더 많이 냈습니다(정밀도 30~46%, [breken](https://breken.ai/benchmark)). 같은 모델을 다시 돌려도 지적의 57~63%만 다시 나왔습니다(PROBE). 그래서 세 단계로 거릅니다.
  1. 인용한 코드가 실제로 있는지 검사합니다.
  2. 모든 파일을 실제로 읽었는지 검사합니다.
  3. 재현 스크립트를 메인 Claude가 직접 다시 돌려 확인합니다.
- "다른 계열 모델"이 "같은 모델을 새로 한 번 더 돌리는 것"보다 나은지는 아직 증명되지 않았습니다. 실무 기록은 섞는 쪽이 낫다고 했지만, 사전 등록한 비교 실험에서는 차이가 없었습니다. 그래서 두 방법을 다 씁니다. 다른 계열 모델도 붙이고, 새로 띄운 Claude 하위 에이전트도 붙입니다.
- 첫 실제 실행은 소스 파일 16개를 2개 섹션으로 나눠 진행했습니다.
  - **스캔:** 스캐너들이 지적 47개를 냈고, 모두 실제로 존재하는 코드를 인용했습니다.
  - **재현:** 중복을 합쳐 후보 26개로 만든 뒤 재현해 보니 확인됨 8개, 그럴듯함 1개, 기각 17개였습니다. 기각된 것은 대부분 "실제로 일어나긴 하지만 실사용에서는 도달할 수 없는" 경계 사례였습니다.
  - **재확인:** 확인된 8개는 메인 세션에서 다시 돌려도 모두 같은 결과가 나왔습니다.
  - **확인된 버그의 성격:** 핵심 방법이 틀린 값을 내는 버그는 없었습니다. 전부 평가 도구나 재현성 쪽 버그였습니다. 시드를 하나만 주면 벤치마크가 멈춤, 난수 생성기 종류를 고정하지 않음, 경로를 원래대로 되돌리지 않음, 표본 추출 간격이 창 간격과 겹침.
  - **모델별 기여:** Sol이 8개 모두를 찾았고, Claude 하위 에이전트 3개, Astra 2개(한 섹션만 담당), Neon 1개였습니다.
  - **함께 고친 도구 버그 2개:**
    - 파일 이름에 영문이 아닌 글자가 있으면 조용히 빠졌습니다.
    - 문서 파일까지 코드처럼 훑었습니다.

### 사용량 확인은 각 도구가 이미 내놓는 정보를 읽는다
- **Codex:** 사용량을 보여주는 명령은 없지만, 요청할 때마다 요금제의 5시간·주간 `rate_limits`를 로컬 세션 기록에 남깁니다. `usage.py`는 그중 가장 최근 것을 읽고, 그 정보가 몇 분 전 것인지 함께 표시합니다.
- **Antigravity:** print 모드에서 `/usage`를 보내면 모델을 부르지 않고 토큰 0으로 바로 답합니다.
- **Claude:** 요금제 한도는 데스크톱 앱의 사용량 조회 기능으로 읽습니다. 헤드리스 `claude -p /usage`는 현재 세션 비용만 보여주고 요금제 한도는 보여주지 않습니다.
- **API 키:** 회사 API로 볼 수 있는 건 기껏해야 관리자 키로 조회하는 사용 금액이고, 선불 잔액은 볼 수 없습니다. 그래서 API 키를 쓸 때는 금액을 추측하지 않고, 어떤 키 변수가 설정됐는지와 결제 콘솔 링크만 알려줍니다.

### 그 밖의 선택
- **Python 표준 라이브러리만 씁니다.** 같은 스크립트가 Windows, macOS, Linux에서 그대로 돕니다.
- **git은 로컬에서만 씁니다.** 워커를 격리하려고 프로젝트에 `git init`은 할 수 있지만 원격 추가나 push는 하지 않습니다. worktree는 프로젝트 밖에 두고, 브랜치에는 `mt/` 접두사를 붙입니다.
- **모든 지시서 첫 줄에 우선순위 문장을 둡니다**("사양서와 규칙 파일이 이 지시서보다 우선한다"). 오케스트레이션 도구가 끼워 넣은 지시가 사용자 규칙을 5번 중 4번 덮어쓴 사례가 있었는데, 이 문장 하나를 넣자 3번 중 3번 해결됐습니다([t3code discussion](https://github.com/pingdotgg/t3code/discussions/31737)).

## 라이선스

[MIT](LICENSE)
