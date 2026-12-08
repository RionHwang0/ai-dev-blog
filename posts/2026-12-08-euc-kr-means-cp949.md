---
title: '"EUC-KR"이라고 적혀 있으면 CP949로 읽어야 한다 — 문서 파서 여러 곳에서 같은 버그를 고친 기록'
date: 2026-12-08
description: 한국어 메일, HTML, XML, 큐 시트가 깨지는 원인을 따라가 보면 대부분 같은 자리에서 만납니다. "EUC-KR"이라는 라벨을 곧이곧대로 믿고 엄격한 EUC-KR 디코더로 읽는 코드입니다. 왜 깨지는지, 어떻게 고치는지, 오픈소스 여러 곳에 보낸 수정을 정리했습니다.
tags: [인코딩, cp949, euc-kr, 문서파싱, rag, 오픈소스]
slug: euc-kr-means-cp949
---

한국어 문서를 RAG 파이프라인에 넣다 보면 가끔 본문이 `�c 사장님`처럼 깨지거나, 아예 한자처럼 보이는 문자열이 됩니다. 에러는 나지 않습니다. 검색 결과가 이상해진 뒤에야 알게 됩니다.

지난주 문서 파서와 RAG 도구 몇 곳에 이 문제를 고치는 PR을 보내면서, 원인이 거의 언제나 한 줄로 정리된다는 걸 알게 됐습니다.

> 문서가 스스로 "EUC-KR"이라고 말해도, 실제 내용은 CP949인 경우가 많다.

[TOC]

## 왜 깨지나

EUC-KR은 KS X 1001 완성형 한글 **2,350자**만 2바이트로 담습니다. 현대 한글 음절은 11,172자이니, 나머지 8,822자는 들어갈 자리가 없습니다. 마이크로소프트가 이 빈자리를 채우려고 만든 확장이 CP949(통합형 한글, UHC)입니다. `똠`, `햏`, `쓩` 같은 글자가 CP949에만 있습니다.

문제는 CP949로 저장된 문서도 대부분 스스로를 `EUC-KR`이나 `ks_c_5601-1987`이라고 부른다는 점입니다. 메일 헤더, HTML `<meta charset>`, XML 선언 모두 그렇습니다. 그래서 브라우저는 오래전에 결론을 냈습니다. [WHATWG Encoding Standard](https://encoding.spec.whatwg.org/#euc-kr)는 `euc-kr`, `ks_c_5601-1987`, `korean`, `windows-949` 같은 라벨을 모두 하나의 인코딩으로 묶고, 그 디코더는 사실상 CP949 전체를 읽습니다.

Python은 다릅니다. `euc_kr` 코덱은 엄격한 EUC-KR이라 CP949 확장 바이트를 만나면 실패합니다.

```python
>>> "똠 사장님".encode("cp949").decode("euc_kr")
UnicodeDecodeError: 'euc_kr' codec can't decode byte 0x8c ...
>>> "똠 사장님".encode("cp949").decode("euc_kr", "replace")
'�c 사장님'
>>> "똠 사장님".encode("cp949").decode("cp949")
'똠 사장님'
```

`errors="replace"`로 읽으면 한 글자가 `�`와 엉뚱한 ASCII 한 글자로 바뀝니다. 디코딩이 실패했을 때 다른 인코딩으로 넘어가는 코드라면 더 나쁩니다. BeautifulSoup은 windows-1252로, 어떤 메일 파서는 GB18030으로 넘어가서 문서 전체가 깨집니다.

참고로 Python `euc_kr`로 *인코딩*하면 `똠`도 성공합니다. KS X 1001의 8바이트 조합 표현(`\xa4\xd4\xa4\xa8\xa4\xc7\xa4\xb1`)을 쓰기 때문입니다. 그래서 "우리 테스트에서는 잘 되는데요"가 나오기 쉽습니다. 테스트 데이터를 Python으로 만들면 실제 문서와 다른 바이트가 나옵니다.

## 어떻게 고치나

여러 저장소에서 결국 같은 세 가지 규칙으로 정리됐습니다.

1. **라벨이 EUC-KR 계열이면 CP949로 읽는다.** `euc-kr`, `ks_c_5601-1987`, `korean`, `windows-949`, `cp949`, `uhc` 등을 한 곳에서 정규화합니다. CP949는 EUC-KR의 상위 집합이라, 진짜 EUC-KR 문서도 똑같이 읽힙니다.
2. **이미 있는 디코더를 확인한다.** Go의 `golang.org/x/text/encoding/korean.EUCKR`은 이름과 달리 CP949 전체를 읽습니다. 이 경우에는 새 디코더가 필요 없고, 인식하지 못하던 라벨(`cp949`, `ms949`, `uhc`, `x-windows-949`)만 연결하면 됩니다.
3. **라벨이 틀렸을 가능성도 남긴다.** `euc-kr`이라고 선언했지만 실제로는 UTF-8인 파일도 있습니다. CP949로 실패하면 UTF-8을 시도하는 순서를 유지하고, 이 경우를 테스트로 고정해 둡니다.

테스트는 반드시 **CP949에만 있는 글자**로 만들어야 합니다. `안녕하세요`는 EUC-KR과 CP949에서 바이트가 같아서, 버그가 있어도 통과합니다.

## 보낸 수정

| 프로젝트 | 증상 | 상태 |
|---|---|---|
| [RAGFlow #23248](https://github.com/infiniflow/ragflow/pull/23248) | `cp949`·`uhc` 라벨 메일이 GB18030으로 읽혀 한자처럼 깨짐 | 병합 |
| [Filee #2131](https://github.com/KnifeLemon/Filee/pull/2131) | 한국어 CP949 큐 시트를 한국어가 아닌 PC에서 열면 BIN 파일 이름이 깨져 변환 실패 | 병합 |
| [txtai #1797](https://github.com/neuml/txtai/pull/1797) | `euc-kr` HTML이 windows-1252로 넘어가 전체가 깨짐 | 리뷰 중 (언어별이 아닌 일반적인 방법으로 바꾸는 중) |
| [Unstructured #4891](https://github.com/Unstructured-IO/unstructured/pull/4891) | `ks_c_5601-1987` 메일 본문에 `�` 연속 | 리뷰 중 |
| [Unstructured #4892](https://github.com/Unstructured-IO/unstructured/pull/4892) | `encoding="EUC-KR"`로 선언된 XML이 깨짐 | 리뷰 중 |
| [RAGFlow #23249](https://github.com/infiniflow/ragflow/pull/23249) | 인코딩 표시 없이 8비트 그대로 들어온 메일 헤더 | 리뷰 중 |

리뷰에서 배운 점도 있습니다. txtai 관리자는 "한국어 지원은 좋지만 너무 하드코딩되어 있다, 일반적인 방법은 없느냐"고 물었습니다. 맞는 지적입니다. 같은 문제는 일본어(`shift_jis` → `cp932`), 중국어(`gb2312` → `gbk`)에도 있습니다. 그래서 언어 하나만 다루는 예외 대신, 라벨을 실제 코덱으로 바꾸는 작은 표로 고치는 방향을 제안했습니다. WHATWG 표를 그대로 따르면 언어를 따로 신경 쓸 필요가 없습니다.

## 내 코드에서 확인하는 법

한국어 문서를 다루는 파이프라인이라면 다음 한 줄로 확인할 수 있습니다.

```python
sample = "똠방각하 쓩 햏".encode("cp949")
# 이 바이트를 "charset=euc-kr" 메일·HTML·XML에 담아 파서에 넣고,
# 결과에 '똠방각하'가 그대로 나오는지 본다.
```

나오지 않는다면, 라벨을 정규화하는 한 군데만 고치면 대부분 해결됩니다. 위 PR들의 변경도 대개 수십 줄 안쪽입니다.

한국어 문서 파서의 다른 문제(줄바꿈 뒤 글자 누락, 병합 셀 밀림)는 [HWP 파서 8종 실측 비교](/posts/hwp-parser-benchmark/)에 정리해 두었습니다.
