# CLAUDE.md — 부산권 복지·상담 입시 길잡이

## 프로젝트 목적

부산·경남 소재 4년제 대학의 사회복지·상담 계열 학과 입시 정보를 수집·구조화하고,  
수험생과 학부모가 자연어로 질문할 수 있는 RAG 기반 에이전트를 개발하는 석사 연구 프로젝트입니다.

## 절대 규칙

- `data/raw_pdfs/` 안의 원본 PDF는 **읽기 전용**입니다. 절대 수정·삭제·이동하지 마세요.
- 개인정보(수험번호, 성명 등)가 포함된 데이터는 코드에 하드코딩하지 마세요.

## 폴더 역할

| 폴더 | 설명 |
|------|------|
| `data/raw_pdfs/` | 원본 PDF — 읽기 전용 |
| `data/extracted_text/` | PDF에서 추출한 페이지별 TXT. 파일명 규칙: `{원본파일명}.txt` |
| `data/structured_csv/` | 정형화된 입시 데이터. 파일명 규칙: `{대학}_{전형유형}.csv` |
| `scripts/` | 데이터 처리 스크립트 (추출 → 정제 → 구조화) |
| `prompts/` | 에이전트용 시스템/사용자 프롬프트 템플릿 |
| `outputs/` | 에이전트가 생성한 비교표, 리포트 등 |
| `.claude/agents/` | Claude Code 서브에이전트 YAML 정의 |

## 코딩 규칙

- Python 3.10+ 사용, 타입 힌트 권장
- PDF 파싱: `pdfplumber` 우선 사용 (한국어 레이아웃 처리에 유리)
- 인코딩: 모든 TXT/CSV 파일은 **UTF-8**로 저장
- CSV 구분자: 쉼표(`,`), 헤더 포함
- 스크립트는 `data/` 폴더 기준 상대 경로 또는 `pathlib.Path`로 경로 처리

## 텍스트 추출 출력 형식

각 TXT 파일 내 페이지 구분은 아래 형식을 따릅니다:

```
========== PAGE 1 ==========
(페이지 본문)

========== PAGE 2 ==========
(페이지 본문)
```

## 현재 데이터 파일

```
data/raw_pdfs/
  부산대학교수시모집요강.pdf
  부산대학교정시모집요강.pdf
  부산대학교입시결과.pdf
  동아대학교수시모집요강.pdf
  동아대학교정시모집요강.pdf
  동아대학교입시결과.pdf
```

## 작업 순서 (파이프라인)

1. `scripts/extract_pdf_text.py` — PDF → TXT (페이지별)
2. (예정) `scripts/parse_admission_info.py` — TXT → CSV 구조화
3. (예정) `scripts/build_vector_index.py` — CSV/TXT → 벡터 인덱스
4. (예정) `.claude/agents/` — Q&A 에이전트 정의

## 실행 환경

- Python 3.10+
- 필수 패키지: `pdfplumber`
- 선택 패키지: `pandas`, `openai` / `anthropic` (RAG 단계에서 추가)
