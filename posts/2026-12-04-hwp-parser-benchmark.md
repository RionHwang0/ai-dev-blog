---
title: HWP 파서 12종 실측 비교 — RAG에 넣을 한글 문서, 어떤 변환기를 써야 할까
date: 2026-12-04
description: 공개 HWP/HWPX → 마크다운 파서 12종을 실제 정부 보도자료 198건과 정답이 있는 합성 문서 13종으로 비교했습니다. 본문 누락, 줄바꿈 버그, 병합 셀 처리에서 차이가 크게 갈렸습니다.
tags: [hwp, hwpx, rag, 문서파싱, 벤치마크]
slug: hwp-parser-benchmark
discussion: https://github.com/RionHwang0/hwp-parser-bench/issues
---

> **2026-12-12 업데이트:** 처음 글(보도자료 50건, 합성 12종, 파서 8종)을 문서 198건, 합성 13종, 파서 12종 기준으로 다시 쟀습니다. 숫자와 일부 결론을 새 결과에 맞게 고쳤습니다. 새로 들어온 파서 가운데 LlamaIndex HWP 리더와 syhwp는 외부 기여자가 직접 추가해 주었습니다.

2026년 5월부터 공공기관 문서 시스템에서 HWPX 사용이 의무화되면서, HWP/HWPX를 LLM이 읽을 수 있는 마크다운으로 바꿔 주는 오픈소스가 한꺼번에 늘었습니다. README를 보면 하나같이 "표 지원"이라고 적혀 있습니다. RAG 파이프라인에 넣기 전에 정말 그런지 직접 재 봤습니다.

결론부터 말하면 **모든 파서가 모든 파일을 열기는 했지만, 무엇이 빠지는지는 크게 달랐습니다.** 어떤 파서는 줄바꿈 뒤의 글자를 조용히 버리고, 어떤 파서는 병합 셀을 무시해 숫자를 엉뚱한 열에 붙입니다. 둘 다 에러가 나지 않아서, 검색 품질이 떨어진 뒤에야 알게 되는 종류의 문제입니다.

벤치마크 코드와 결과는 [hwp-parser-bench](https://github.com/RionHwang0/hwp-parser-bench)에 공개했습니다. 파서마다 문서마다 출력 원문을 저장하므로 모든 점수를 직접 확인할 수 있습니다.

[TOC]

## 무엇을 비교했나

| 파서 | 버전 | 형식 | 출력 |
|---|---|---|---|
| [unhwp](https://github.com/iyulab/unhwp) | 0.24.2 | HWP, HWPX | 마크다운 (Rust 확장) |
| [kordoc](https://github.com/chrisryugj/kordoc) | 4.25.41 | HWP, HWPX 외 | 마크다운 (Node.js) |
| [rhwp-python](https://github.com/DanMeon/rhwp-python) | 0.8.1 | HWP, HWPX | 마크다운 |
| [xberg](https://github.com/xberg-io/xberg) | 1.5.5 | HWP, HWPX 외 | 마크다운 |
| [hwpx2md](https://pypi.org/project/hwpx2md/) | 0.1.0 | HWP, HWPX | 마크다운 번들 |
| [pyhwp2md](https://pypi.org/project/pyhwp2md/) | 0.1.3 | HWP, HWPX | 마크다운 |
| [syhwp](https://pypi.org/project/syhwp/) | 0.0.8 | HWP, HWPX | 마크다운 |
| [openhanji](https://pypi.org/project/openhanji/) | 0.1.0 | HWPX | 마크다운 |
| [airun-hwp](https://pypi.org/project/airun-hwp/) | 0.3.1 | HWPX | 마크다운 |
| [pyhwpxlib](https://pypi.org/project/pyhwpxlib/) | 0.18.3 | HWPX | HTML |
| [pyhwp](https://github.com/mete0r/pyhwp) | 0.1b15 | HWP | HTML / 텍스트 |
| [LlamaIndex HWP 리더](https://pypi.org/project/llama-index-readers-hwp/) (llama-index-readers-hwp) | 0.7.0 | HWP | 텍스트 |

모두 README에 적힌 기본 사용법 그대로 호출했습니다. 문서 두 묶음으로 쟀습니다.

- **실제 공문서 198건:** 정책브리핑(korea.kr)에 올라온 보도자료 첨부 파일입니다(HWPX 105건, HWP 93건). 두 번에 나눠 모았습니다. 처음에는 최신 보도자료를, 두 번째에는 HWP를 더 모으려고 예전 페이지를 뒤졌습니다. 두 번째 묶음에 표 안의 표, 글상자, 표 제목, 수식, 채워 넣은 신청서처럼 까다로운 문서가 들어왔습니다.
- **합성 문서 13종:** 2단 머리글, 세로 병합, 신청서 양식, 여러 문단이 든 셀, 표 안의 표, 빈 셀, 각주, 글과 표가 번갈아 나오는 문서, 260블록짜리 긴 보고서, 캡션 달린 떠 있는 그림 등 파서가 자주 틀리는 경우를 하나씩 담았습니다. 각 경우를 HWPX와 HWP로 모두 만들었고, 내용을 알고 만든 문서라 정답이 정확히 있습니다.

syhwp는 합성 문서로만 쟀습니다. LlamaIndex HWP 리더는 HWP만 읽습니다.

## 결과: 실제 공문서

**HWPX 105건** (정답: 문서 자체의 XML)

| 파서 | 본문 | 표 내용 보존 | 표 셀 위치 | 표 완전 일치 | 속도(중앙값) |
|---|---|---|---|---|---|
| unhwp | **100.0%** | **100.0%** | 99.3% | **99.5%** | **2ms** |
| kordoc | **100.0%** | **100.0%** | 95.1% | 88.9% | 373ms |
| rhwp-python | 99.5% | 99.9% | **99.8%** | 98.8% | 5ms |
| openhanji | 95.8% | 99.3% | 99.4% | 92.3% | 12ms |
| hwpx2md | 95.7% | 99.0% | 98.7% | 91.7% | 8ms |
| pyhwpxlib | 99.8% | **100.0%** | 82.5% | 55.5% | 105ms |
| xberg | 99.9% | 99.9% | 81.7% | 55.4% | 5ms |
| pyhwp2md | 98.6% | 99.3% | 81.1% | 51.8% | 7ms |
| airun-hwp | 95.6% | 99.3% | 81.1% | 51.8% | 86ms |

**HWP 93건** (정답: 한컴오피스가 파일에 저장하는 미리보기 텍스트)

| 파서 | 본문 | 속도(중앙값) |
|---|---|---|
| kordoc | **99.6%** | 271ms |
| rhwp-python | 98.9% | 3ms |
| unhwp | 98.6% | **1ms** |
| hwpx2md | 98.3% | 9ms |
| LlamaIndex HWP 리더 | 98.3% | **1ms** |
| xberg | 96.0% | 3ms |
| pyhwp (`hwp5html`) | 90.2% | 296ms |
| pyhwp (`hwp5txt`) | 41.9% | 195ms |
| pyhwp2md | 8.3% | 100ms |

어떤 파서도 멈추지 않았습니다. pyhwp의 `hwp5html`만 HWP 3건에서 120초 제한을 넘겨 0점으로 셌습니다.

합성 문서 결과까지 포함한 전체 표는 [results/summary.md](https://github.com/RionHwang0/hwp-parser-bench/blob/main/results/summary.md)에 있습니다. 합성 문서에서는 kordoc과 unhwp가 HWPX·HWP 모두 표와 각주를 100% 재현했습니다. 새로 넣은 제목 점수(제목이 마크다운·HTML 제목으로 남았는지)에서는 차이가 컸습니다.
- kordoc: HWPX·HWP 모두 100%
- pyhwp2md: HWPX 100%
- unhwp: 40%
- openhanji, hwpx2md: 37.5%
- 나머지 파서: 대부분 0%

본문은 그대로 남기면서 문서 구조만 평평하게 만드는 경우인데, 제목을 기준으로 청크를 나누는 RAG에서는 차이가 납니다.

## 발견 1: 문단 안 줄바꿈 뒤의 글자가 사라진다

hwpx2md, openhanji, airun-hwp 세 파서가 같은 문장들을 놓쳤습니다. 실제 보도자료 HWPX에서 이 셋의 본문 점수가 95.6~95.8%에 머문 이유입니다. 서로 다른 프로젝트가 똑같이 틀린다면 공통 원인이 있습니다. 원문 XML을 열어 보니 이런 모양이었습니다.

```xml
<hp:t>&lt;붙임&gt; 1. 수료식 개요<hp:lineBreak/>2. 수료식 사진<hp:lineBreak/>3. 캄보디아 재활의료인력 초청연수 개요</hp:t>
```

한글에서 Shift+Enter로 넣은 줄바꿈은 `<hp:t>` 안에 `<hp:lineBreak/>` 요소로 들어가고, 그 뒤 글자는 이 요소의 꼬리 텍스트(tail)가 됩니다. XML 라이브러리에서 `element.text`만 읽으면 첫 줄바꿈 앞부분만 나옵니다. 세 파서의 출력에는 `<붙임> 1. 수료식 개요`만 남았습니다. 같은 이유로 "폭염(일최고기온 전국평균 39.6℃)" 같은 문장에서 수치가 빠진 경우도 있었습니다.

공문서는 붙임 목록, 담당자 정보, 개조식 항목에 줄바꿈을 많이 씁니다. 에러 없이 일부만 빠지기 때문에, 검색이 안 되는 이유를 나중에 찾기가 특히 어려운 유형입니다.

## 발견 2: 병합 셀을 무시하면 숫자가 다른 연도에 붙는다

2단 머리글 표에서 차이가 가장 선명했습니다.

| 구분 | 2025년 | | 2026년 | |
|---|---|---|---|---|
| | 상반기 | 하반기 | 상반기 | 하반기 |
| 서울 | 80 | 92 | 52 | 12 |

병합 정보를 버리는 파서(pyhwpxlib, pyhwp2md, airun-hwp)는 이 표를 이렇게 냅니다.

```text
| 구분 | 2025년 | 2026년 |
| 상반기 | 하반기 | 상반기 | 하반기 |
| 서울 | 80 | 92 | 52 | 12 |
```

글자는 다 남아 있습니다(표 내용 보존 99.3~100%). 하지만 "2026년"이 두 번째 열 위로 당겨져서, LLM은 92를 2026년 값으로 읽게 됩니다. 실제 보도자료의 표에서 이 세 파서가 셀 위치를 맞힌 비율은 81~83%였고, 표 전체를 정확히 맞힌 비율은 52~56%였습니다. 예산표, 통계표처럼 머리글이 두 줄인 표가 많은 공문서에서는 치명적입니다. xberg 1.5.5도 세로로 병합된 칸 아래의 셀을 한 열 왼쪽으로 옮겨 비슷한 점수(셀 위치 81.7%)가 나왔습니다.

병합 셀을 제대로 다루는 파서는 두 가지 방식을 씁니다.
- kordoc, openhanji: 병합 셀을 HTML `rowspan`/`colspan`으로 그대로 내보냅니다.
- unhwp, hwpx2md: 병합된 칸을 비워 마크다운 격자를 맞춥니다.

두 방식 모두 위치는 정확합니다.

## 발견 3: 장식용 표는 파서마다 다르게 처리한다

보도자료에는 "보도자료" 제목 상자, 헤드라인 상자, "참고 1" 머리띠처럼 모양을 내려고 1행이나 1열짜리 표를 쓴 곳이 많습니다. 처음에는 kordoc과 unhwp의 표 점수가 50% 안팎으로 나왔는데, 열어 보니 이런 장식용 표를 일부러 일반 문장으로 풀어낸 것이었습니다. RAG에는 오히려 좋은 선택이라, 2행 2열 이상인 표만 표로 채점하고 장식용 표의 글자는 본문으로 채점하도록 기준을 바꿨습니다.

비슷하게, 한글의 글머리표(□, ○, -)를 마크다운 목록으로 바꾸거나 빼는 것도 감점하지 않습니다. 채점할 때 공백, 마크다운·HTML 기호, 글머리 기호는 정답과 출력 양쪽에서 똑같이 지우고, **내용이 빠졌거나 틀렸거나 자리가 바뀐 경우만** 점수에 반영합니다.

## 그래서 무엇을 쓸까

- **HWP와 HWPX가 섞여 있고 하나만 고른다면 unhwp나 kordoc.**
  - 둘 다 본문 누락이 없었고 각주까지 남깁니다(unhwp는 암호화된 배포용 문서 1건만 예외).
  - unhwp는 문서당 수 ms로 대량 처리에 유리하고, 실제 HWPX 표를 통째로 정확히 맞힌 비율도 가장 높았습니다(99.5%).
  - kordoc은 실제 HWP 본문 점수가 가장 높고(99.6%) 제목 구조도 남기며, PDF·DOCX·스캔 이미지(OCR)까지 한 도구로 처리합니다. 대신 표 제목 행을 표 위 문단으로 빼내는 선택 때문에 표 셀 위치 점수는 95.1%로 나옵니다.
- **HWPX 표 셀 위치가 가장 중요하다면 rhwp-python.** 실제 공문서 표의 셀 위치 정확도가 99.8%로 가장 높았습니다. 다만 표 안의 표를 마크다운으로 내보낼 때 안쪽 표를 빠뜨리는 문제가 있어 [재현 자료를 남겨 두었습니다](https://github.com/DanMeon/rhwp-python/issues/35#issuecomment-7438362766).
- **openhanji와 hwpx2md도 표 위치는 정확한 편**입니다(98.7~99.4%). 하지만 줄바꿈 문제가 고쳐지기 전까지는 본문이 일부 빠질 수 있습니다.
- **병합 셀이 많은 표가 있다면** pyhwpxlib, pyhwp2md, airun-hwp, xberg 1.5.5는 결과 표를 한 번 확인하고 쓰는 것이 안전합니다.
- **어떤 파서를 쓰든** 자기 문서 몇 건으로 직접 확인하는 것을 권합니다. 벤치마크의 `bench/adapters/`에 어댑터를 추가하면 같은 기준으로 잴 수 있습니다.

## 한계

- 합성 HWP 파일은 python-hwpx의 HWP 저장 기능으로 만들었고, 이 기능은 아직 실험 단계입니다. kordoc, unhwp, pyhwp는 이 파일을 완벽하게 읽었지만, 한컴오피스가 만든 파일은 아닙니다. 그래서 합성 HWP 결과는 따로 표시했습니다. 실제 HWP 문서 결과에는 이 문제가 없습니다.
- 실제 HWP 문서는 바이너리라 독립적인 정답을 만들 수 없어, 한컴오피스가 저장해 두는 미리보기 텍스트(PrvText)를 기준으로 썼습니다. 문서 앞부분만 담고 표 구조는 없어서 HWP는 본문과 순서만 채점했습니다. 미리보기에 예전 초안이 섞인 파일이 1건 있어, 그 파일은 모든 파서가 똑같이 3분의 1을 잃습니다.
- 처음 모은 HWP 25건은 농식품부·농진청 자료 비중이 높습니다. 두 번째 묶음에서 신청서, 표 안의 표, 글상자, 수식이 들어왔지만, 보도자료는 짧은 문서라 긴 보고서는 아직 다루지 못했습니다.
- 모든 파서를 기본 옵션으로 돌렸습니다. 옵션을 바꾸면 결과가 달라질 수 있습니다.

설정이 잘못된 파서가 있으면 [이슈](https://github.com/RionHwang0/hwp-parser-bench/issues)나 PR로 알려 주세요. 확인되는 대로 다시 재고 이 글도 고치겠습니다. 파서 추가, 합성 문서·공공누리 문서 추가, 채점 개선 같은 [입문용 이슈](https://github.com/RionHwang0/hwp-parser-bench/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)도 열어 두었습니다.

**덧붙임: 발견한 문제를 고치는 PR을 각 프로젝트에 보냈습니다** (12월 4일, 12일 갱신). 위 표는 모두 배포된 버전 기준입니다.

- **이미 병합된 수정**
  - **xberg** (1.5.5 다음 버전부터 반영):
    - [#3742](https://github.com/xberg-io/xberg/pull/3742) HWPX 병합 셀
    - [#3743](https://github.com/xberg-io/xberg/pull/3743) HWP 표 순서
    - [#3744](https://github.com/xberg-io/xberg/pull/3744) 표 안의 표
    - [#3746](https://github.com/xberg-io/xberg/pull/3746) HWP 공백 뒤 글자 유실
  - **kordoc:**
    - [#274](https://github.com/chrisryugj/kordoc/pull/274) HWP의 쓰이지 않는 그림
    - [#275](https://github.com/chrisryugj/kordoc/pull/275) 변경 추적으로 지운 글
- **메인테이너가 반영했고 아직 릴리스 전인 수정**
  - **unhwp:**
    - [#8](https://github.com/iyulab/unhwp/pull/8) 캡션 안의 표
    - [#9](https://github.com/iyulab/unhwp/pull/9) 글상자 뒤 글자 유실
    - [#10](https://github.com/iyulab/unhwp/pull/10) 배포용 문서 표시
- **검토를 기다리는 수정**
  - **줄바꿈 문제:** [openhanji#6](https://github.com/sxa-lab/openhanji/pull/6), [airun-hwp#1](https://github.com/chaeya/airun-hwp/pull/1). 패치를 적용하면 처음 25건의 HWPX에서 openhanji는 본문 99.8%·표 완전 일치 100%, airun-hwp는 둘 다 100%가 됩니다.
  - **병합 셀 문제:** [airun-hwp#2](https://github.com/chaeya/airun-hwp/pull/2)
  - **pyhwp:** [#248](https://github.com/mete0r/pyhwp/pull/248) 누름틀 안의 글, [#249](https://github.com/mete0r/pyhwp/pull/249) 각주. 적용하면 처음 25건의 HWP에서 `hwp5html` 본문이 82.6%에서 100%로 오릅니다.
- **수정을 보내지 못한 곳:** hwpx2md는 공개 저장소가 없습니다.
