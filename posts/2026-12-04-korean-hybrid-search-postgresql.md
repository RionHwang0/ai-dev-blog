---
title: PostgreSQL에서 한국어 하이브리드 검색 제대로 하기 — 형태소 BM25 + pgvector
date: 2026-12-04
description: PostgreSQL 전문 검색은 '대한민국에서'와 '대한민국의'를 다른 단어로 봅니다. 형태소 분석과 SQL 안의 BM25로 이 문제를 풀고, KorQuAD로 측정한 결과를 정리했습니다.
tags: [postgresql, pgvector, rag, 한국어검색, bm25]
slug: korean-hybrid-search-postgresql
discussion: https://github.com/RionHwang0/kohybrid/issues
---

RAG를 PostgreSQL + pgvector로 만들다 보면 결국 하이브리드 검색이 필요해집니다. 벡터 검색은 의미가 비슷한 문서를 잘 찾지만, 상품 코드나 고유명사, 조항 번호처럼 **글자가 정확히 맞아야 하는 질의**에는 약하기 때문입니다. 그래서 키워드 검색을 함께 돌리고 두 결과를 합칩니다.

문제는 한국어입니다. 이 글에서는 PostgreSQL에서 한국어 키워드 검색이 왜 잘 안 되는지, 그리고 확장 설치 없이 이를 해결하는 방법을 정리합니다. 구현은 [kohybrid](https://github.com/RionHwang0/kohybrid)라는 라이브러리로 공개했습니다.

[TOC]

## PostgreSQL 전문 검색은 한국어 조사를 모른다

PostgreSQL 전문 검색은 텍스트를 `tsvector`로 바꿔 색인합니다. 영어는 `english` 설정이 어간을 추출해 `running`과 `runs`를 `run`으로 묶어 주지만, 한국어 설정은 없습니다. 남는 선택지는 띄어쓰기 단위로 자르는 `simple`뿐입니다.

```sql
SELECT to_tsvector('simple', '한라산은 대한민국에서 가장 높은 산이다');
-- '가장':3 '높은':4 '대한민국에서':2 '산이다':5 '한라산은':1
```

한국어는 조사와 어미가 단어에 붙기 때문에, `대한민국에서`·`대한민국의`·`대한민국은`이 모두 다른 토큰이 됩니다. "대한민국의 가장 높은 산은?"으로 검색하면 위 문장과 겹치는 토큰이 `가장`, `높은` 두 개뿐이고, `산은`과 `산이다`는 아예 다른 단어로 취급됩니다.

## 흔한 우회 방법과 그 비용

- **바이그램(pg_bigm)**: 텍스트를 두 글자씩 잘라 색인합니다. 조사가 붙어도 `대한`, `한민`, `민국`이 남으니 잘 찾습니다. 다만 확장을 설치해야 해서 관리형 DB에서는 지원 여부를 확인해야 하고, 색인이 커지고, `민국에` 같은 의미 없는 조각도 함께 매칭됩니다.
- **Elasticsearch/OpenSearch + Nori**: 품질은 좋지만 검색 시스템이 하나 더 생깁니다. 벡터는 Postgres에, 키워드는 ES에 두고 동기화하는 운영 비용이 따라옵니다.
- **DB 안에 한국어 파서 설치**: `textsearch_ko` 같은 C 확장은 RDS, Cloud SQL, Azure 같은 관리형 DB에 설치할 수 없습니다.

## 접근: 형태소 분석은 앱에서, 검색은 PostgreSQL에서

파서를 DB에 넣을 수 없다면, 분석을 DB 밖에서 하면 됩니다. kohybrid는 문서를 저장하기 전에 [Kiwi](https://github.com/bab2min/kiwipiepy) 형태소 분석기로 내용어만 남기고, 결과를 평범한 `tsvector` 컬럼에 넣습니다.

```text
한라산은 대한민국에서 가장 높은 산이다   →  한라산 대한민국 높다 산
대한민국의 가장 높은 산은?              →  대한민국 높다 산
PostgreSQL 16에서 벡터를 검색했습니다   →  postgresql 16 벡터 검색
```

규칙은 단순합니다. 명사, 숫자, 외국어, 어근은 그대로 두고, 동사와 형용사는 사전형(`높은` → `높다`)으로 바꾸고, 조사, 어미, 문장부호는 버립니다. 이제 질의와 문서가 같은 형태소로 만납니다.

구현에서 한 가지 함정이 있었습니다. 분석 결과를 `to_tsvector('simple', '...')`로 넣으면 PostgreSQL 파서가 문장부호 기준으로 **다시 자릅니다**. `C++`의 `+`가 사라지는 식입니다. 그래서 kohybrid는 형태소를 `'한라산':1 '대한민국':2 ...` 형태의 `tsvector` 리터럴로 직접 만들어 넣습니다. 파서를 거치지 않으니 분석 결과가 그대로 보존됩니다.

## ts_rank에는 IDF가 없다

형태소로 매칭을 고쳐도 순위 문제가 남습니다. PostgreSQL의 `ts_rank`는 단어가 문서에 몇 번 나오는지만 보고, **그 단어가 전체 문서에서 얼마나 흔한지는 보지 않습니다.** 모든 문서에 나오는 `하다`와 두 문서에만 나오는 고유명사가 같은 무게를 받습니다.

검색 엔진이 쓰는 BM25는 이 문제를 IDF(역문서빈도)로 풉니다. BM25를 계산하려면 단어별 문서 빈도, 문서 길이, 평균 문서 길이가 필요합니다. kohybrid는 이 통계를 문서 테이블 옆의 보조 테이블 세 개에 두고, **문장 단위 트리거(statement-level trigger)와 전이 테이블(transition table)**로 INSERT, UPDATE, DELETE 때마다 갱신합니다.

- `<table>_bm25_terms`: 단어별 문서 빈도
- `<table>_bm25_stats`: 문서 수와 전체 길이
- `<table>_bm25_postings`: 단어 → (문서, 단어 빈도, 문서 길이) 역색인

트리거로 관리하니 라이브러리를 거치지 않고 SQL로 직접 지운 행도 통계에 반영됩니다. 처음에는 역색인 없이 질의 시점에 후보 문서의 `tsvector`를 풀어 단어 빈도를 셌는데, 문서가 늘수록 느려져서 역색인 테이블을 따로 두는 방식으로 바꿨습니다. 같은 데이터에서 질의당 18.6ms가 9.5ms로 줄었습니다.

## 하이브리드는 SQL 한 번으로

키워드 후보와 벡터 후보는 Reciprocal Rank Fusion(RRF)으로 합칩니다. 점수 척도가 다른 두 검색 결과를 순위만으로 합치는 방법이라, 가중치를 따로 튜닝하지 않아도 안정적입니다. 두 후보 목록 추출과 합치기를 CTE로 묶어 쿼리 한 번에 처리합니다.

```sql
WITH vec AS (  -- pgvector: 코사인 거리 순 상위 N개
  SELECT id, row_number() OVER (ORDER BY embedding <=> $1) AS rank ...
), kw AS (     -- 형태소 BM25 상위 N개
  ...
)
SELECT id, COALESCE(1.0 / (60 + vec.rank), 0) + COALESCE(1.0 / (60 + kw.rank), 0) AS score
FROM vec FULL OUTER JOIN kw USING (id)
ORDER BY score DESC LIMIT 5;
```

결과마다 `vector_rank`와 `keyword_rank`를 함께 돌려주니, 어떤 검색이 그 문서를 찾았는지 바로 확인할 수 있습니다.

## 측정: KorQuAD 1.0

[KorQuAD 1.0](https://korquad.github.io/) dev 세트로 키워드 검색 품질을 쟀습니다. 질문 5,774개마다 그 질문이 만들어진 문단을 964개 문단 중에서 찾는 과제입니다. 모든 방식을 같은 PostgreSQL 16에서 돌렸고, 질의어 중 하나라도 맞으면 후보로 삼았습니다.

| 방식 | R@1 | R@5 | R@10 | MRR@10 |
|---|---|---|---|---|
| PostgreSQL `simple` + ts_rank | 0.720 | 0.848 | 0.877 | 0.775 |
| 글자 바이그램 + ts_rank | 0.887 | 0.979 | 0.989 | 0.927 |
| 형태소 + ts_rank | 0.882 | 0.970 | 0.981 | 0.921 |
| **형태소 + BM25 (kohybrid 기본값)** | **0.896** | **0.980** | **0.988** | **0.934** |

기본 설정 대비 정답 문단을 1위로 찾는 비율이 72.0%에서 89.6%로 올랐습니다.

솔직하게 덧붙일 점도 있습니다.

- 같은 `ts_rank` 조건에서는 **바이그램이 형태소보다 약간 낫습니다**(0.887 대 0.882). KorQuAD 질문은 문단의 표현을 거의 그대로 가져다 쓴 경우가 많아, 글자 조각 매칭에 유리한 데이터입니다. 대신 바이그램 색인은 형태소의 약 두 배 크기였고, 순수 SQL 기준 질의 시간도 약 4배였습니다.
- BM25는 정확도가 가장 높지만 공짜는 아닙니다. 같은 데이터에서 `HybridStore.search` 기준(형태소 분석 포함) 질의당 9.9ms로, ts_rank의 2.9ms보다 느리고 역색인이 문서 테이블의 약 1.8배 공간을 씁니다. 지연이 중요하면 `ranking="ts_rank"`로 바꿀 수 있습니다.
- 벡터 검색과 하이브리드 결과는 임베딩 모델에 따라 달라서 이번 표에는 넣지 않았습니다. 질문을 바꿔 쓴(paraphrase) 한국어 데이터셋으로 하이브리드까지 측정하는 것이 다음 과제입니다.

재현 스크립트는 저장소의 [`benchmarks/korquad_keyword.py`](https://github.com/RionHwang0/kohybrid/blob/main/benchmarks/korquad_keyword.py)에 있습니다.

## 사용법

```bash
pip install "kohybrid[binary]"
```

```python
import psycopg
from kohybrid import HybridStore

def embed(texts):  # OpenAI, Azure OpenAI, BGE-M3 등 어떤 임베딩이든
    ...

conn = psycopg.connect("postgresql://user:pass@localhost/db")
store = HybridStore(conn, "docs", dimensions=1024, embed=embed)
store.create_table()  # 테이블 + GIN/HNSW 인덱스 + BM25 트리거

store.add(["대한민국의 수도는 서울이다.", "한라산은 대한민국에서 가장 높은 산이다."])

for hit in store.search("대한민국에서 제일 높은 산", k=3):
    print(hit.score, hit.vector_rank, hit.keyword_rank, hit.content)
```

LangChain을 쓰고 있다면 리트리버로 바로 연결할 수 있습니다.

```python
from kohybrid.langchain import KohybridRetriever  # pip install "kohybrid[binary,langchain]"

retriever = KohybridRetriever(store=store, k=5)
docs = retriever.invoke("대한민국에서 제일 높은 산")
```

필요한 것은 pgvector 확장뿐이라 RDS, Aurora, Cloud SQL, Azure Database for PostgreSQL, Supabase, Neon에서 그대로 동작합니다. 키워드 검색만 쓸 때는 pgvector도 필요 없습니다.

## 남은 일

- 질문을 바꿔 쓴 한국어 질의셋과 임베딩을 포함한 하이브리드 벤치마크
- 비동기 API, LlamaIndex 연동
- 수백만 건 규모에서 BM25 지연 최적화

kohybrid는 MIT 라이선스입니다. 써 보시고 버그나 제안이 있으면 [이슈](https://github.com/RionHwang0/kohybrid/issues)로 남겨 주세요. 도움이 됐다면 [GitHub 스타](https://github.com/RionHwang0/kohybrid)도 큰 힘이 됩니다.
