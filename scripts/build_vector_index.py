"""
1단계: CSV 5개 → ChromaDB 벡터 인덱스 구축
실행: python scripts/build_vector_index.py

컬렉션: welnavi_busan  (text-embedding-3-small, cosine)
메타데이터 스키마: university, univ_code, doc_type, year, source_file, status
"""
from __future__ import annotations

import csv
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from openai import OpenAI

ROOT       = Path(__file__).resolve().parent.parent
CHROMA_DIR = ROOT / "chroma_db"
CSV_DIR    = ROOT / "data" / "structured_csv"

load_dotenv(ROOT / ".env")

COLLECTION_NAME = "welnavi_busan"

UNIV_CODES: dict[str, str] = {
    "부산대학교":       "pusan",
    "동아대학교":       "donga",
    "부경대학교":       "pknu",
    "경성대학교":       "kyungsung",
    "동의대학교":       "deu",
    "신라대학교":       "silla",
    "동서대학교":       "dongseo",
    "동명대학교":       "tu",
    "고신대학교":       "kosin",
    "부산가톨릭대학교": "cup",
    "부산외국어대학교": "bufs",
}

CSV_FILES: dict[str, str] = {
    "universities": "universities.csv",
    "departments":  "departments.csv",
    "susi":         "susi_admissions.csv",
    "jeongsi":      "jeongsi_admissions.csv",
    "results":      "admission_results.csv",
}

DOC_TYPES: dict[str, str] = {
    "universities": "대학",
    "departments":  "학과",
    "susi":         "수시",
    "jeongsi":      "정시",
    "results":      "입시결과",
}

_SKIP = {"확인 필요", "전체이미지(텍스트추출불가)", ""}


def _g(row: dict, key: str) -> str:
    v = row.get(key, "").strip()
    return v if v not in _SKIP else "정보없음"


def row_to_text(table: str, row: dict[str, str]) -> str:
    if table == "universities":
        return (
            f"{_g(row,'university_name')} 소재지 {_g(row,'region')}, "
            f"유형 {_g(row,'school_type')}, 입학처 {_g(row,'admission_url')}"
        )
    if table == "departments":
        return (
            f"{_g(row,'university_name')} {_g(row,'department_name')} "
            f"분류 {_g(row,'category')}, 관련도 {_g(row,'relation_level')}"
        )
    if table == "susi":
        return (
            f"{_g(row,'university_name')} {_g(row,'department_name')} "
            f"{_g(row,'admission_type')} 수시 전형명 {_g(row,'selection_name')}, "
            f"모집인원 {_g(row,'recruitment_count')}명, "
            f"전형방법 {_g(row,'student_record_method')}, "
            f"면접 {_g(row,'interview')}, 수능최저 {_g(row,'csat_minimum')}"
        )
    if table == "jeongsi":
        return (
            f"{_g(row,'university_name')} {_g(row,'department_name')} "
            f"정시 {_g(row,'group_type')}군 모집인원 {_g(row,'recruitment_count')}명, "
            f"국어 {_g(row,'korean_ratio')} 수학 {_g(row,'math_ratio')} "
            f"영어 {_g(row,'english_ratio')} 탐구 {_g(row,'inquiry_ratio')}"
        )
    if table == "results":
        return (
            f"{_g(row,'university_name')} {_g(row,'department_name')} "
            f"{_g(row,'year')}학년도 {_g(row,'admission_type')} "
            f"경쟁률 {_g(row,'competition_rate')}:1, "
            f"평균등급 {_g(row,'average_grade')}, 최저등급 {_g(row,'final_grade')}, "
            f"충원합격 {_g(row,'additional_pass_count')}명"
        )
    return str(row)


def main() -> None:
    openai_client = OpenAI()
    chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))

    try:
        chroma_client.delete_collection(COLLECTION_NAME)
        print(f"기존 컬렉션 '{COLLECTION_NAME}' 삭제")
    except Exception:
        pass

    collection = chroma_client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    print(f"컬렉션 '{COLLECTION_NAME}' 생성\n")

    total_docs = 0

    for table, filename in CSV_FILES.items():
        csv_path = CSV_DIR / filename
        with csv_path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))

        doc_type = DOC_TYPES[table]
        texts, ids, metas = [], [], []

        for i, row in enumerate(rows):
            text      = row_to_text(table, row)
            univ_name = row.get("university_name", "")
            univ_code = UNIV_CODES.get(univ_name, "unknown")
            year_str  = row.get("year", "")
            year      = int(year_str) if year_str.isdigit() else 0

            texts.append(text)
            ids.append(f"{univ_code}_{table}_{i:04d}")
            metas.append({
                "university":  univ_name,
                "univ_code":   univ_code,
                "doc_type":    doc_type,
                "year":        year,
                "source_file": filename,
                "status":      "active",
            })

        print(f"  [{filename}] {len(rows)}행 임베딩 중...", end="", flush=True)

        BATCH = 100
        all_embeddings: list[list[float]] = []
        for start in range(0, len(texts), BATCH):
            batch = texts[start : start + BATCH]
            resp  = openai_client.embeddings.create(
                input=batch,
                model="text-embedding-3-small",
            )
            all_embeddings.extend(item.embedding for item in resp.data)

        collection.add(
            ids=ids,
            documents=texts,
            embeddings=all_embeddings,
            metadatas=metas,
        )
        print(f" → {len(rows)}개 저장 완료")
        total_docs += len(rows)

    print(f"\n완료: 총 {total_docs}개 문서 ChromaDB 저장")
    print(f"저장 위치: {CHROMA_DIR}")
    print(f"컬렉션:    {COLLECTION_NAME}")


if __name__ == "__main__":
    main()
