"""
WelNavi Busan — Agentic RAG Core
search_rag (ChromaDB) + search_web (Tavily) + GPT-4o 에이전트 루프
SSE 스트리밍 제너레이터 제공
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Generator

import chromadb
from dotenv import load_dotenv
from openai import OpenAI
from tavily import TavilyClient

ROOT        = Path(__file__).resolve().parent
DATA_DIR    = ROOT / "data" / "structured_csv"
CHROMA_DIR  = Path(os.getenv("CHROMA_PERSIST_DIR", str(ROOT / "chroma_db")))
PROMPTS_DIR = ROOT / "prompts"
COLLECTION  = "welnavi_busan"

load_dotenv(ROOT.parent / ".env")
load_dotenv(ROOT / ".env")

# ── ChromaDB ──────────────────────────────────────────────────────────────────

_collection_cache = None


def _get_collection():
    global _collection_cache
    if _collection_cache is not None:
        return _collection_cache
    if not CHROMA_DIR.exists():
        return None
    try:
        client            = chromadb.PersistentClient(path=str(CHROMA_DIR))
        _collection_cache = client.get_collection(COLLECTION)
        return _collection_cache
    except Exception:
        return None


def search_rag(query: str, university: str | None = None, top_k: int = 5) -> str:
    collection = _get_collection()
    if collection is None:
        return "[RAG 미사용] `python ingest/index.py`를 먼저 실행하세요."

    oc = OpenAI()
    embedding = oc.embeddings.create(
        input=[query], model="text-embedding-3-small"
    ).data[0].embedding

    where: dict | None = {"university": university} if university else None
    n = min(top_k, collection.count())
    if n == 0:
        return "벡터 DB에 문서가 없습니다."

    try:
        results = collection.query(
            query_embeddings=[embedding],
            n_results=n,
            where=where,
            include=["documents", "metadatas"],
        )
    except Exception as e:
        return f"RAG 검색 오류: {e}"

    docs  = results["documents"][0]
    metas = results["metadatas"][0]
    if not docs:
        return "관련 데이터를 찾을 수 없습니다."

    parts = []
    for doc, meta in zip(docs, metas):
        src   = meta.get("source_file", "")
        dtype = meta.get("doc_type", "")
        univ  = meta.get("university", "")
        parts.append(f"[📄 {src} | {univ} | {dtype}]\n{doc}")
    return "\n\n".join(parts)


def search_web(query: str) -> str:
    try:
        client  = TavilyClient()
        results = client.search(
            query=query, search_depth="basic", max_results=5, include_answer=True
        )
        parts: list[str] = []
        if results.get("answer"):
            parts.append(f"[AI 요약]\n{results['answer']}")
        for r in results.get("results", []):
            parts.append(
                f"[🌐 {r.get('title', '')}]\n"
                f"URL: {r.get('url', '')}\n"
                f"{r.get('content', '')[:500]}"
            )
        return "\n\n".join(parts) if parts else "검색 결과 없음"
    except Exception as e:
        return f"웹 검색 오류: {e}"


# ── Tools ─────────────────────────────────────────────────────────────────────

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_rag",
            "description": (
                "ChromaDB에 저장된 입시 데이터를 의미 기반으로 검색합니다. "
                "모집인원·수능최저·전형방법·경쟁률·합격등급 등 저장된 데이터에는 이 도구를 우선 사용합니다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query":      {"type": "string",  "description": "검색 쿼리"},
                    "university": {"type": "string",  "description": "특정 대학명 필터 (선택)"},
                    "top_k":      {"type": "integer", "description": "반환 결과 수 (기본 5)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_web",
            "description": (
                "웹에서 최신 입시 정보를 검색합니다. "
                "원서 접수 일정·전형 변경사항·장학금 등 RAG에 없는 최신 정보에 사용합니다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "검색어"},
                },
                "required": ["query"],
            },
        },
    },
]


def _dispatch(name: str, args: dict, univ_filter: str | None) -> str:
    if name == "search_rag":
        if univ_filter and "university" not in args:
            args["university"] = univ_filter
        return search_rag(**args)
    if name == "search_web":
        return search_web(args["query"])
    return f"알 수 없는 도구: {name}"


# ── 컨텍스트 조립 ──────────────────────────────────────────────────────────────

def _read_csv(name: str) -> list[dict]:
    path = DATA_DIR / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _rows_to_text(rows: list[dict]) -> str:
    if not rows:
        return "  (데이터 없음)"
    return "\n".join(
        f"  {i}. " + ", ".join(f"{k}: {v}" for k, v in row.items())
        for i, row in enumerate(rows, 1)
    )


def _build_db_context() -> str:
    sections = [
        ("【대학교 목록】",                  _read_csv("universities.csv")),
        ("【관련 학과 목록】",               _read_csv("departments.csv")),
        ("【수시 전형 정보 (2027학년도)】",  _read_csv("susi_admissions.csv")),
        ("【정시 전형 정보 (2027학년도)】",  _read_csv("jeongsi_admissions.csv")),
        ("【입시 결과 (2026학년도)】",       _read_csv("admission_results.csv")),
    ]
    parts = ["=== 입시 데이터베이스 ===\n"]
    for title, rows in sections:
        parts += [title, _rows_to_text(rows), ""]
    return "\n".join(parts)


def _load_system_prompt() -> str:
    path   = PROMPTS_DIR / "counseling_prompt.md"
    if not path.exists():
        return "너는 부산권 4년제 대학의 사회복지·상담 계열 입시 전문 상담 에이전트다."
    text   = path.read_text(encoding="utf-8")
    marker = "## 시스템 프롬프트"
    if marker not in text:
        return text
    return text.split(marker, 1)[1].strip()


# ── SSE 스트리밍 에이전트 ─────────────────────────────────────────────────────

def _sse(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


def run_agent_stream(
    message: str,
    univ_filter: str | None = None,
    use_web: bool = True,
) -> Generator[str, None, None]:
    try:
        oc            = OpenAI()
        system_prompt = _load_system_prompt()
        db_context    = _build_db_context()
        use_rag       = _get_collection() is not None
        filter_note   = f"\n※ 대학 필터: {univ_filter}만 검색" if univ_filter else ""

        if use_rag:
            rag_hint = "search_rag 도구로 벡터 DB를 먼저 검색하고, 없는 정보는 search_web으로 보완하세요."
        elif use_web:
            rag_hint = "search_web 도구로 최신 정보를 검색하여 답변하세요."
        else:
            rag_hint = "제공된 데이터베이스를 바탕으로 답변하세요."

        user_message = (
            db_context
            + f"\n\n질문: {message}{filter_note}\n\n{rag_hint}"
        )

        if use_rag and use_web:
            active_tools: list | None = TOOLS
        elif use_rag:
            active_tools = [TOOLS[0]]
        elif use_web:
            active_tools = [TOOLS[1]]
        else:
            active_tools = None

        messages: list[dict] = [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_message},
        ]

        for _ in range(5):
            kwargs: dict = {
                "model":    "gpt-4o",
                "messages": messages,
            }
            if active_tools:
                kwargs["tools"]       = active_tools
                kwargs["tool_choice"] = "auto"

            response = oc.chat.completions.create(**kwargs)
            choice   = response.choices[0]

            if choice.finish_reason != "tool_calls":
                break

            messages.append(choice.message)
            for tc in choice.message.tool_calls:
                args = json.loads(tc.function.arguments)
                name = tc.function.name
                yield _sse({"type": "tool_start", "name": name, "query": args.get("query", "")})
                result = _dispatch(name, args, univ_filter)
                messages.append({
                    "role":         "tool",
                    "content":      result,
                    "tool_call_id": tc.id,
                })

        stream = oc.chat.completions.create(
            model="gpt-4o", max_tokens=8192, messages=messages, stream=True
        )
        for chunk in stream:
            text = chunk.choices[0].delta.content or ""
            if text:
                yield _sse({"type": "token", "content": text})

    except Exception as e:
        yield _sse({"type": "error", "message": str(e)})

    yield _sse({"type": "done"})
