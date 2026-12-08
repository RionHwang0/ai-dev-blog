---
title: 에이전트가 인용한 숫자, 원본 셀로 확인하기 — korean-docs-mcp 0.3
date: 2026-12-08
description: korean-docs-mcp 0.3에 Excel 수치를 원본 셀·단위·기간 머리글과 대조하는 도구와, HWPX 표의 병합 셀을 지문이 담긴 참조로 다시 여는 도구를 넣었습니다. 같은 줄에 있는 분기 매출과 연간 매출을 구분하는 예제로 설명합니다.
tags: [mcp, rag, excel, hwpx, 검증]
slug: korean-docs-mcp-source-cells
discussion: https://github.com/RionHwang0/korean-docs-mcp/issues
---

[korean-docs-mcp](/posts/korean-docs-mcp/)는 에이전트가 로컬의 한글 문서를 검색하게 해 주는 MCP 서버입니다. 검색이 잘 되기 시작하자 다음 문제가 보였습니다. 에이전트가 문서에서 숫자를 찾아 답에 넣을 때, **그 숫자가 정말 그 의미의 숫자인지** 아무도 확인하지 않습니다.

재무제표의 같은 줄에는 분기 금액과 누적 금액이 나란히 있습니다. 보도자료의 표에서는 병합된 셀 하나가 여러 행을 대표합니다. 검색 조각만 보고 인용하면 숫자는 맞는데 기간이나 단위가 틀린 답이 나옵니다. 사람이 검토할 때도 "이 숫자 어디서 나왔지?"를 다시 찾아야 합니다.

0.3에서는 이 확인을 도구 두 개로 만들었습니다.

[TOC]

## 같은 줄의 매출 두 개

Microsoft가 공개한 2025 회계연도 4분기 손익계산서(Excel)의 `Income Statements` 시트 12행에는 `Total revenue`가 두 번 나옵니다.

| 셀 | 값 (백만 달러) | 같은 열의 머리글 |
|---|---:|---|
| B12 | 76,441 | B6 · Three Months Ended June 30, / B8 · 2025 |
| F12 | 281,724 | F6 · Twelve Months Ended June 30, / F8 · 2025 |

둘 다 "2025년 매출"입니다. 하지만 "2025 회계연도 연간 매출"이라고 인용할 수 있는 것은 F12뿐입니다. 검색 결과로 표 조각을 받은 에이전트가 앞쪽 숫자를 고르는 실수는 충분히 일어날 수 있습니다.

## verify_excel_claim: 주장을 구조로 적게 한다

새 도구 `verify_excel_claim`은 에이전트에게 "이 숫자 맞아?"를 묻지 않습니다. 대신 주장을 항목별로 적게 합니다.

```python
verify_excel_claim(
    path=".../msft-fy25-q4.xlsx",
    sheet="Income Statements",
    cell="B12",
    metric="Total revenue",
    value="76441",
    unit="million",
    year=2025,
    months=12,
)
```

서버는 셀의 값, 표 위쪽의 단위 표기(`(In millions, ...)`), 같은 열의 기간 머리글과 연도를 찾아 주장과 비교하고, 판단에 쓴 셀을 그대로 돌려줍니다.

```json
{
 "status": "mismatch",
 "reasons": ["Source period length is 3"],
 "evidence": {
  "B12": "76441",
  "A4": "(In millions, except per share amounts) (Unaudited)",
  "B6": "Three Months Ended June 30,",
  "B8": "2025",
  "A12": "      Total revenue",
  "A9": "Revenue:"
 }
}
```

F12로 같은 주장을 하면 `match`가 나오고, 근거에는 `F6: Twelve Months Ended June 30,`이 들어갑니다. 판정은 `match`, `mismatch`, `insufficient`(근거 셀을 찾지 못함) 세 가지입니다.

몇 가지를 더 바꿔 넣어 봤습니다.

| 주장 | 판정 | 이유 |
|---|---|---|
| F12 = 281.724 billion, 2025, 12개월 | match | 단위를 바꿔도 같은 값 |
| F12 = 281.7 billion | mismatch | 값이 다름 (원본 281724 million) |
| F12 = 281724 thousand | mismatch | 단위가 다름 |
| F12 = 281724 million, **2024년** | mismatch | 원본 연도는 2025 |
| D12 = 64727 million, 2024, 3개월 | match | 전년 같은 분기 열 |

`281.7 billion`을 틀렸다고 하는 것은 일부러 그렇게 둔 것입니다. 반올림을 얼마나 허용할지는 문맥마다 다르고, 검증 도구가 너그러우면 "대충 맞음"이 "확인됨"으로 둔갑합니다. 반올림한 수치를 쓰고 싶다면 에이전트가 원본 값을 먼저 확인한 뒤 반올림했다고 밝히는 편이 낫습니다.

단위는 `one`, `thousand`, `million`, `billion` 외에 한국 문서에 흔한 `ten_thousand`(만), `hundred_million`(억), 그리고 `percent`, `per_share`를 받습니다. 시트 한 장에 표가 여러 개면 `region`으로 머리글을 포함한 범위를 지정할 수 있습니다. 검증 로직은 따로 떼어 [sheetclaim](https://github.com/RionHwang0/sheetclaim) 패키지로 공개했습니다.

## find_hwpx_cells: 인용한 셀로 다시 돌아가기

HWPX 쪽 문제는 조금 다릅니다. 검색 색인에는 표가 마크다운으로 바뀌어 들어가고, 0.2부터는 병합 셀의 값을 걸친 모든 행에 채워 넣습니다. 검색에는 좋지만, 그 결과 "이 글자가 원본 표의 어느 셀이었는지"는 흐려집니다.

`find_hwpx_cells`는 색인이 아니라 HWPX 원본의 표를 직접 읽어 글자를 찾고, 셀의 위치와 병합 크기를 돌려줍니다. 식품의약품안전처 보도자료에서 `표시기준 및 가이드라인`을 찾으면 이렇게 나옵니다.

```json
{
 "section": 0, "table": 4, "row": 1, "column": 2,
 "row_span": 2, "column_span": 2,
 "text": "상담창구, 표시기준 및 가이드라인",
 "reference": "hwpx:3b6e5cbe…f2c7/0/4/1/2"
}
```

중요한 것은 `reference`입니다. 섹션·표·행·열 앞에 **파일 전체의 SHA-256**이 붙어 있습니다. 에이전트가 답에 이 참조를 남겨 두면, 나중에 같은 도구에 `reference`만 넘겨 그 셀을 다시 열 수 있습니다. 문서가 그 사이에 수정됐다면 해시가 달라져 참조가 거부됩니다. "그때 본 그 판본의 그 셀"이 아니면 확인됐다고 말하지 않는 것입니다. 이 부분도 [hwpxrefs](https://github.com/RionHwang0/hwpxrefs)로 분리했습니다.

## 직접 돌려 보기

공개 문서 두 개를 내려받아 실제 MCP 서버를 띄우고 위 과정을 그대로 확인하는 예제가 있습니다. API 키는 필요 없습니다.

```sh
uv run --python 3.12 --script https://raw.githubusercontent.com/RionHwang0/korean-docs-mcp/main/examples/source_cells.py
```

```
B12 · 76441 · mismatch · B6: Three Months Ended June 30,
F12 · 281724 · match · F6: Twelve Months Ended June 30,
상담창구, 표시기준 및 가이드라인 · 표 4, 1행 2열 · 2행 × 2열 병합
hwpx:3b6e5cbe774f2c0d74bae7ada45ab4f26268e10f99389aea2743e9033ff2f3c7/0/4/1/2
```

예제는 내려받은 파일의 SHA-256부터 확인합니다. 원본이 바뀌면 결과가 달라지니, 바뀌었다면 아예 멈추게 했습니다. Claude나 Cursor에서 같은 흐름을 질문으로 따라 하는 방법은 [한국어 빠른 시작](https://github.com/RionHwang0/korean-docs-mcp/blob/main/docs/quickstart-ko.md)에 있습니다.

## 도구 설명도 다시 썼다

도구가 일곱 개로 늘면서 에이전트가 언제 무엇을 불러야 하는지가 더 중요해졌습니다. 0.2부터 모든 도구에 MCP 주석(읽기 전용, 파괴적, 멱등)을 달고, 모든 매개변수에 예시가 있는 설명을 붙이고, 설명문에 "언제 쓰는지"를 적었습니다. 예를 들어 `search`의 검색어 설명에는 "문장 전체보다 낱말 몇 개가 낫다"고 적어 두었습니다. 형태소 BM25는 실제로 그렇기 때문입니다.

MCP 서버 목록 사이트 Glama의 도구 설명 품질 점수(TDQS)는 12월 5일에 3.7이었고, 설명을 고친 뒤인 지금은 4.2입니다. 일곱 도구 모두 A를 받았습니다. 점수 자체보다, 같은 기준으로 설명문을 다시 읽어 보니 "이 도구는 경로를 어디서 받아 오지?" 같은 빈칸이 실제로 보였다는 점이 더 쓸모 있었습니다.

## 한계

- **Excel은 `.xlsx`만**, HWPX는 **표 안의 글자만** 찾습니다. 본문 문단이나 HWP 5.0 파일의 셀 참조는 아직 없습니다.
- **한국식 누적 머리글을 아직 잘못 읽습니다.** 기간 머리글은 영문 `Three/Twelve Months Ended`와 `분기`, `반기`, `3개월`, `연간` 같은 한국어 표기를 읽고, 단위도 `(단위: 백만원)`, `억원`을 알아봅니다. 그런데 글을 쓰며 분기보고서 모양의 표(`당3분기` 아래 `3개월`과 `누적` 두 열)를 만들어 시험해 보니, `누적` 열의 9개월 금액을 3개월 매출이라고 주장해도 `match`가 나왔습니다. `분기`라는 글자만 보고 3개월로 읽기 때문입니다. 다음 버전에서 가장 먼저 고칠 부분이고([재현 코드와 함께 이슈로 올려 두었습니다](https://github.com/RionHwang0/sheetclaim/issues/1)), 그 전까지 한국 분기보고서의 누적 금액에는 이 판정을 믿지 마세요.
- 검증은 에이전트가 **부를 때만** 일어납니다. 서버가 답을 가로채 검사하지는 않습니다. 프롬프트나 클라이언트 설정에서 "숫자를 인용할 때는 확인 도구를 먼저 불러라"고 적어 두는 것을 권합니다.

## 마치며

검색 서버로 시작했지만, 실제로 써 보니 에이전트에게 필요한 것은 "찾기" 다음의 "확인"이었습니다. 0.3의 두 도구는 답을 대신 만들지 않습니다. 에이전트가 인용한 숫자와 글자가 원본의 어느 셀에서 왔는지, 그 셀이 주장과 같은 의미인지를 근거 셀과 함께 돌려줄 뿐입니다.

자기 문서에서 판정이 예상과 다르게 나오면, 공개 가능한 머리글 구조와 넣은 주장, 기대한 판정을 [이슈](https://github.com/RionHwang0/korean-docs-mcp/issues)로 남겨 주세요. 특히 한국어 재무제표 머리글 사례가 있으면 큰 도움이 됩니다.
