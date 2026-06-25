"""
WelNavi Busan — 부산 사회복지·상담 계열 입시 상담 AI
v2.1: Agentic RAG (ChromaDB + Tavily) + QuickBar + 탭 UI
실행: streamlit run app.py
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI
from tavily import TavilyClient

try:
    import chromadb
    _CHROMA_AVAILABLE = True
except ImportError:
    _CHROMA_AVAILABLE = False

# ── 환경 설정 ──────────────────────────────────────────────────────────────────

ROOT        = Path(__file__).resolve().parent
CHROMA_DIR  = ROOT / "chroma_db"
DATA_DIR    = ROOT / "data" / "structured_csv"
PROMPTS_DIR = ROOT / "prompts"
OUTPUTS_DIR = ROOT / "outputs"
OUTPUTS_DIR.mkdir(exist_ok=True)

load_dotenv(ROOT / ".env")

COLLECTION_NAME = "welnavi_busan"

# ── 데이터 로드 ────────────────────────────────────────────────────────────────

@st.cache_data
def load_all_data() -> dict[str, list[dict[str, str]]]:
    def _read(name: str) -> list[dict[str, str]]:
        with (DATA_DIR / name).open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    return {
        "universities": _read("universities.csv"),
        "departments":  _read("departments.csv"),
        "susi":         _read("susi_admissions.csv"),
        "jeongsi":      _read("jeongsi_admissions.csv"),
        "results":      _read("admission_results.csv"),
    }


@st.cache_data
def load_system_prompt() -> str:
    text   = (PROMPTS_DIR / "counseling_prompt.md").read_text(encoding="utf-8")
    marker = "## 시스템 프롬프트"
    if marker not in text:
        raise ValueError(f"'{marker}' 마커를 찾을 수 없습니다.")
    return text.split(marker, 1)[1].strip()


# ── ChromaDB ──────────────────────────────────────────────────────────────────

@st.cache_resource
def get_chroma_collection():
    if not _CHROMA_AVAILABLE or not CHROMA_DIR.exists():
        return None
    try:
        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        return client.get_collection(COLLECTION_NAME)
    except Exception:
        return None


def search_rag(query: str, university: str | None = None, top_k: int = 5) -> str:
    """ChromaDB 코사인 유사도 검색"""
    collection = get_chroma_collection()
    if collection is None:
        return (
            "[RAG 미사용] 벡터 DB가 구축되지 않았습니다. "
            "터미널에서 `python scripts/build_vector_index.py`를 먼저 실행하세요."
        )

    openai_client = OpenAI()
    embedding = openai_client.embeddings.create(
        input=[query],
        model="text-embedding-3-small",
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


# ── 웹 검색 ──────────────────────────────────────────────────────────────────

def execute_web_search(query: str) -> str:
    try:
        client  = TavilyClient()
        results = client.search(
            query=query,
            search_depth="basic",
            max_results=5,
            include_answer=True,
        )
        parts: list[str] = []
        if results.get("answer"):
            parts.append(f"[AI 요약]\n{results['answer']}")
        for r in results.get("results", []):
            parts.append(
                f"[🌐 {r.get('title', '')}]\n"
                f"URL: {r.get('url', '')}\n"
                f"{r.get('content', '')[:600]}"
            )
        return "\n\n".join(parts) if parts else "검색 결과를 찾을 수 없습니다."
    except Exception as e:
        return f"웹 검색 오류: {e}"


# ── Tools 정의 ────────────────────────────────────────────────────────────────

TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "search_rag",
            "description": (
                "ChromaDB에 저장된 입시 데이터를 의미 기반으로 검색합니다. "
                "요강·모집인원·수능최저·전형방법·경쟁률·합격등급 등 "
                "저장된 데이터 질문에는 이 도구를 우선 사용합니다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "검색 쿼리 (예: '부경대학교 사회복지 수시 모집인원')",
                    },
                    "university": {
                        "type": "string",
                        "description": "특정 대학만 검색할 때 대학명 (선택). 전체 검색 시 생략.",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "반환할 최대 결과 수 (기본 5)",
                    },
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
                "RAG에 없는 최신 정보·원서 접수 일정·전형 변경사항·장학금 정보에 사용합니다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "검색어 (예: '부산대 2027 수시 원서접수 일정')",
                    },
                },
                "required": ["query"],
            },
        },
    },
]


def _dispatch_tool(name: str, args: dict) -> str:
    if name == "search_rag":
        return search_rag(**args)
    if name == "search_web":
        return execute_web_search(args["query"])
    return f"알 수 없는 도구: {name}"


# ── Agentic 실행 ──────────────────────────────────────────────────────────────

def run_agentic_counseling(
    system_prompt: str,
    user_message: str,
    search_log,
    use_web: bool = True,
) -> str:
    openai_client = OpenAI()
    active_tools  = TOOLS if use_web else [TOOLS[0]]  # web 꺼도 RAG는 유지
    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {"role": "user",   "content": user_message},
    ]

    for _ in range(5):
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            tools=active_tools,
            tool_choice="auto",
        )
        choice = response.choices[0]
        if choice.finish_reason != "tool_calls":
            break

        messages.append(choice.message)
        for tc in choice.message.tool_calls:
            args = json.loads(tc.function.arguments)
            name = tc.function.name
            icon = "📄 RAG" if name == "search_rag" else "🌐 웹"
            with search_log:
                st.info(f"{icon} 검색: **{args.get('query', '')}**")
            result = _dispatch_tool(name, args)
            messages.append({
                "role":         "tool",
                "content":      result,
                "tool_call_id": tc.id,
            })

    def _stream():
        stream = openai_client.chat.completions.create(
            model="gpt-4o",
            max_tokens=8192,
            messages=messages,
            stream=True,
        )
        for chunk in stream:
            text = chunk.choices[0].delta.content or ""
            if text:
                yield text

    return st.write_stream(_stream())


def run_simple_counseling(system_prompt: str, user_message: str) -> str:
    client = OpenAI()

    def _stream():
        stream = client.chat.completions.create(
            model="gpt-4o",
            max_tokens=8192,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_message},
            ],
            stream=True,
        )
        for chunk in stream:
            text = chunk.choices[0].delta.content or ""
            if text:
                yield text

    return st.write_stream(_stream())


# ── 컨텍스트 조립 ──────────────────────────────────────────────────────────────

def _records_to_text(rows: list[dict[str, str]]) -> str:
    if not rows:
        return "  (데이터 없음)"
    return "\n".join(
        f"  {i}. " + ", ".join(f"{k}: {v}" for k, v in row.items())
        for i, row in enumerate(rows, 1)
    )


def build_db_context(data: dict[str, list[dict[str, str]]]) -> str:
    sections = [
        ("【대학교 목록】",                  data["universities"]),
        ("【관련 학과 목록】",               data["departments"]),
        ("【수시 전형 정보 (2027학년도)】",  data["susi"]),
        ("【정시 전형 정보 (2027학년도)】",  data["jeongsi"]),
        ("【입시 결과 (2026학년도)】",       data["results"]),
    ]
    parts = ["=== 입시 데이터베이스 ===\n"]
    for title, rows in sections:
        parts += [title, _records_to_text(rows), ""]
    return "\n".join(parts)


def format_student_info(info: dict[str, str]) -> str:
    return (
        "=== 학생 정보 ===\n"
        f"내신 평균: {info['gpa_average']}등급\n"
        f"과목별 내신: 국어 {info['korean_grade']}등급 / "
        f"영어 {info['english_grade']}등급 / 사회 {info['social_grade']}등급\n"
        f"봉사 시간: {info['volunteer_hours']}시간\n"
        f"복지·상담 관련 활동: {info['welfare_activity']}\n"
        f"모의고사: 국어 {info['mock_korean']}등급 / "
        f"영어 {info['mock_english']}등급 / 탐구 {info['mock_inquiry']}등급\n"
        f"면접 자신감: {info['interview_confidence']}\n"
        f"희망 학과: {info['preferred_dept']}\n"
        f"추가 조건: {info['extra_condition']}"
    )


def build_user_message(
    data: dict,
    info: dict[str, str],
    univ_filter: str | None = None,
    use_rag: bool = True,
) -> str:
    filter_note = f"\n※ 대학 필터: {univ_filter}만 검색" if univ_filter else ""
    rag_hint = (
        "저장된 수치 데이터는 search_rag 도구로 먼저 검색하고, "
        "RAG에 없는 최신 정보(일정·변경사항)는 search_web으로 보완해 주세요."
        if use_rag else
        "데이터베이스에 없는 최신 정보는 search_web 도구를 활용해 주세요."
    )
    return (
        build_db_context(data)
        + "\n"
        + format_student_info(info)
        + filter_note
        + "\n\n위 학생 정보와 입시 데이터베이스를 바탕으로 "
        "부산권 4년제 대학의 사회복지·상담 관련 학과에 대한 "
        f"수시·정시 지원 전략을 상세히 안내해 주세요. {rag_hint}"
    )


def build_free_question_message(question: str, univ_filter: str | None = None) -> str:
    filter_note = f"\n※ 대학 필터: {univ_filter}만 검색" if univ_filter else ""
    return (
        f"질문: {question}{filter_note}\n\n"
        "search_rag 도구로 벡터 DB에서 관련 데이터를 검색한 후 답변하세요. "
        "DB에 없는 최신 정보나 일정은 search_web으로 보완하세요."
    )


# ── 결과 저장 ──────────────────────────────────────────────────────────────────

def save_result(result: str, info: dict[str, str]) -> Path:
    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = OUTPUTS_DIR / f"counseling_result_{ts}.md"
    header   = "\n".join([
        f"# 입시 상담 결과 — {datetime.now().strftime('%Y년 %m월 %d일 %H:%M')}",
        "",
        format_student_info(info),
        "",
        "---",
        "",
        "## 상담 결과",
        "",
    ])
    out_path.write_text(header + result, encoding="utf-8")
    return out_path


# ── Streamlit UI ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="WelNavi Busan — 입시 상담",
    page_icon="🎓",
    layout="wide",
)

# ── 사이드바 ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("🎓 WelNavi Busan")
    st.caption("부산 사회복지·상담 계열 입시 상담 AI")
    st.divider()

    # 벡터 DB 상태
    _collection = get_chroma_collection()
    if _collection is not None:
        _doc_count = _collection.count()
        st.success(f"📚 벡터 DB: {_doc_count}개 문서 로드됨")
    else:
        st.warning(
            "⚠️ 벡터 DB 미구축\n\n"
            "터미널에서 실행:\n"
            "`python scripts/build_vector_index.py`"
        )

    st.divider()

    # 대학 필터
    try:
        _d = load_all_data()
        _univ_list = [u.get("university_name", "") for u in _d["universities"] if u.get("university_name")]
    except Exception:
        _univ_list = ["부산대학교", "동아대학교", "부경대학교"]

    selected_univs: list[str] = st.multiselect(
        "🏫 대학 필터 (비워두면 전체)",
        options=_univ_list,
        default=[],
    )
    univ_filter: str | None = selected_univs[0] if len(selected_univs) == 1 else None
    if len(selected_univs) > 1:
        st.caption("복수 선택 시 전체 검색 (RAG 필터 미적용)")

    st.divider()

    use_web_search: bool = st.toggle("🌐 웹 검색 보완", value=True)
    st.caption("ON: 최신 정보를 웹에서 자동 보완" if use_web_search else "OFF: RAG + CSV만 사용 (빠름)")

    st.divider()
    st.markdown(
        """
        **주의사항**
        - 합격을 보장하지 않습니다
        - 반드시 최신 모집요강을 직접 확인하세요
        """
    )

# ── 메인 ──────────────────────────────────────────────────────────────────────

st.title("WelNavi Busan — 입시 상담 AI")
st.caption("부산권 사회복지·상담 계열 대학 입시 정보 안내")
st.divider()

tab1, tab2 = st.tabs(["📋 상세 상담 (학생 정보 입력)", "💬 자유 질문 (QuickBar)"])

# ══════════════════════════════════════════════════════════════════════════════
# Tab 1 — 상세 상담 (기존 폼)
# ══════════════════════════════════════════════════════════════════════════════

with tab1:
    with st.form("student_form"):
        st.subheader("학생 기본 정보")

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("##### 내신 성적")
            gpa_average   = st.text_input("내신 평균 등급",       value="4.2", placeholder="예: 3.5")
            korean_grade  = st.text_input("국어 내신 등급",       value="4",   placeholder="1~9")
            english_grade = st.text_input("영어 내신 등급",       value="4",   placeholder="1~9")
            social_grade  = st.text_input("사회(탐구) 내신 등급", value="3",   placeholder="1~9")

        with col2:
            st.markdown("##### 모의고사 성적")
            mock_korean  = st.text_input("모의고사 국어 등급", value="4", placeholder="1~9")
            mock_english = st.text_input("모의고사 영어 등급", value="3", placeholder="1~9")
            mock_inquiry = st.text_input("모의고사 탐구 등급", value="4", placeholder="1~9")

        st.markdown("##### 활동 정보")
        col3, col4 = st.columns(2)
        with col3:
            volunteer_hours      = st.text_input("봉사 시간 (시간)", value="40", placeholder="예: 80")
            interview_confidence = st.selectbox("면접 자신감", options=["하", "중", "상"], index=1)
        with col4:
            welfare_activity = st.text_area(
                "복지·상담 관련 활동",
                value="지역아동센터 봉사, 또래상담 동아리, 청소년 상담 동아리",
                height=90,
                placeholder="예: 노인복지관 봉사, 또래상담 활동",
            )

        st.markdown("##### 희망 조건")
        col5, col6 = st.columns(2)
        with col5:
            preferred_dept  = st.text_input("희망 학과 키워드", value="사회복지 또는 상담 관련")
        with col6:
            extra_condition = st.text_input("추가 조건", value="부산권 통학 가능")

        submitted = st.form_submit_button("상담 시작 →", type="primary", use_container_width=True)

    if submitted:
        student_info: dict[str, str] = {
            "gpa_average":          gpa_average.strip()        or "4.2",
            "korean_grade":         korean_grade.strip()       or "4",
            "english_grade":        english_grade.strip()      or "4",
            "social_grade":         social_grade.strip()       or "3",
            "volunteer_hours":      volunteer_hours.strip()    or "40",
            "welfare_activity":     welfare_activity.strip()   or "없음",
            "mock_korean":          mock_korean.strip()        or "4",
            "mock_english":         mock_english.strip()       or "3",
            "mock_inquiry":         mock_inquiry.strip()       or "4",
            "interview_confidence": interview_confidence,
            "preferred_dept":       preferred_dept.strip()     or "사회복지 또는 상담 관련",
            "extra_condition":      extra_condition.strip()    or "없음",
        }

        st.divider()
        with st.expander("입력된 학생 정보", expanded=False):
            st.code(format_student_info(student_info), language=None)

        st.subheader("상담 결과")
        search_log = st.container()

        try:
            with st.spinner("데이터 준비 중..."):
                data          = load_all_data()
                system_prompt = load_system_prompt()
                use_rag       = get_chroma_collection() is not None
                user_message  = build_user_message(
                    data, student_info, univ_filter, use_rag
                )

            with st.spinner("상담 결과 생성 중..."):
                if use_rag or use_web_search:
                    result_text = run_agentic_counseling(
                        system_prompt, user_message, search_log, use_web_search
                    )
                else:
                    result_text = run_simple_counseling(system_prompt, user_message)

            st.divider()
            col_save, col_dl = st.columns(2)
            with col_save:
                if st.button("결과 파일로 저장", use_container_width=True):
                    out_path = save_result(result_text, student_info)
                    st.success(f"저장 완료: `{out_path.name}`")
            with col_dl:
                ts     = datetime.now().strftime("%Y%m%d_%H%M%S")
                header = (
                    f"# 입시 상담 결과 — {datetime.now().strftime('%Y년 %m월 %d일 %H:%M')}\n\n"
                    + format_student_info(student_info)
                    + "\n\n---\n\n## 상담 결과\n\n"
                )
                st.download_button(
                    label="마크다운으로 다운로드",
                    data=(header + result_text).encode("utf-8"),
                    file_name=f"counseling_result_{ts}.md",
                    mime="text/markdown",
                    use_container_width=True,
                )
        except Exception as e:
            st.error(f"오류: {e}")
            st.info("`.env` 파일의 `OPENAI_API_KEY`와 `TAVILY_API_KEY`를 확인하세요.")

# ══════════════════════════════════════════════════════════════════════════════
# Tab 2 — 자유 질문 (QuickBar)
# ══════════════════════════════════════════════════════════════════════════════

with tab2:
    st.markdown("#### 빠른 질문 (QuickBar)")

    QUICK_QUESTIONS = [
        "부산 사회복지학과 수시 전형 전체 비교해줘",
        "수능최저 없는 전형만 알려줘",
        "면접 없는 교과 전형 어디야?",
        "정시 경쟁률 낮은 학교 알려줘",
        "지역인재 전형이 있는 학교는?",
        "2026년 입시 결과 경쟁률 비교해줘",
    ]

    qcols = st.columns(3)
    for idx, q in enumerate(QUICK_QUESTIONS):
        if qcols[idx % 3].button(q, use_container_width=True, key=f"quick_{idx}"):
            st.session_state["_quick_q"] = q

    st.divider()
    st.markdown("#### 또는 직접 입력")

    free_q     = st.text_input(
        "질문을 입력하세요",
        placeholder="예: 동아대학교 사회복지학과 2026년 경쟁률은?",
        key="free_q_input",
    )
    ask_btn    = st.button("질문하기 →", type="primary", key="ask_btn")

    # QuickBar 버튼 또는 직접 입력 중 우선순위 결정
    question_to_ask: str | None = None
    if "_quick_q" in st.session_state:
        question_to_ask = st.session_state.pop("_quick_q")
    elif ask_btn and free_q.strip():
        question_to_ask = free_q.strip()

    if question_to_ask:
        st.divider()
        st.markdown(f"**질문:** {question_to_ask}")

        search_log2 = st.container()

        try:
            system_prompt2 = load_system_prompt()
            user_msg2      = build_free_question_message(question_to_ask, univ_filter)

            with st.spinner("답변 생성 중..."):
                use_rag2    = get_chroma_collection() is not None
                use_tools2  = use_rag2 or use_web_search
                if use_tools2:
                    result2 = run_agentic_counseling(
                        system_prompt2, user_msg2, search_log2, use_web_search
                    )
                else:
                    result2 = run_simple_counseling(system_prompt2, user_msg2)

            ts2 = datetime.now().strftime("%Y%m%d_%H%M%S")
            st.download_button(
                "답변 다운로드 (.md)",
                data=f"# 질문\n{question_to_ask}\n\n# 답변\n{result2}".encode("utf-8"),
                file_name=f"quick_answer_{ts2}.md",
                mime="text/markdown",
                key=f"dl_{ts2}",
            )

        except Exception as e:
            st.error(f"오류: {e}")
            st.info("`.env` 파일의 API 키를 확인하세요.")
