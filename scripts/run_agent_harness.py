"""
부산권 복지·상담 입시 길잡이 — 상담 에이전트 하네스

사용법:
  python scripts/run_agent_harness.py          # 샘플 학생 자동 사용
  python scripts/run_agent_harness.py --input  # 직접 입력 모드
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

# 프로젝트 루트의 .env 파일 로드
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# ── 경로 설정 ─────────────────────────────────────────────────────────────────

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "structured_csv"
PROMPTS_DIR = ROOT / "prompts"
OUTPUTS_DIR = ROOT / "outputs"

OUTPUTS_DIR.mkdir(exist_ok=True)

# ── CSV 로드 ──────────────────────────────────────────────────────────────────

def _read_csv(filename: str) -> list[dict[str, str]]:
    path = DATA_DIR / filename
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_all_data() -> dict[str, list[dict[str, str]]]:
    return {
        "universities": _read_csv("universities.csv"),
        "departments":  _read_csv("departments.csv"),
        "susi":         _read_csv("susi_admissions.csv"),
        "jeongsi":      _read_csv("jeongsi_admissions.csv"),
        "results":      _read_csv("admission_results.csv"),
    }


# ── CSV → 텍스트 컨텍스트 ────────────────────────────────────────────────────

def _records_to_text(rows: list[dict[str, str]]) -> str:
    if not rows:
        return "  (데이터 없음)"
    lines: list[str] = []
    for i, row in enumerate(rows, 1):
        parts = ", ".join(f"{k}: {v}" for k, v in row.items())
        lines.append(f"  {i}. {parts}")
    return "\n".join(lines)


def build_db_context(data: dict[str, list[dict[str, str]]]) -> str:
    sections = [
        ("【대학교 목록】",                  data["universities"]),
        ("【관련 학과 목록】",               data["departments"]),
        ("【수시 전형 정보 (2027학년도)】",  data["susi"]),
        ("【정시 전형 정보 (2027학년도)】",  data["jeongsi"]),
        ("【입시 결과 (2026학년도)】",       data["results"]),
    ]
    parts: list[str] = ["=== 입시 데이터베이스 ===\n"]
    for title, rows in sections:
        parts.append(title)
        parts.append(_records_to_text(rows))
        parts.append("")
    return "\n".join(parts)


# ── 시스템 프롬프트 로드 ──────────────────────────────────────────────────────

def load_system_prompt() -> str:
    path = PROMPTS_DIR / "counseling_prompt.md"
    text = path.read_text(encoding="utf-8")
    marker = "## 시스템 프롬프트"
    if marker not in text:
        raise ValueError(f"'{marker}' 마커를 {path}에서 찾을 수 없습니다.")
    return text.split(marker, 1)[1].strip()


# ── 학생 정보 ─────────────────────────────────────────────────────────────────

FIELDS: list[tuple[str, str, str]] = [
    ("gpa_average",         "내신 평균 등급          (예: 4.2)",          "4.2"),
    ("korean_grade",        "국어 내신 등급           (예: 4)",             "4"),
    ("english_grade",       "영어 내신 등급           (예: 4)",             "4"),
    ("social_grade",        "사회 내신 등급           (예: 3)",             "3"),
    ("volunteer_hours",     "봉사 시간(시간)          (예: 40)",            "40"),
    ("welfare_activity",    "복지·상담 관련 활동      (예: 또래상담 동아리)", "지역아동센터 봉사, 또래상담 동아리, 청소년 상담 동아리"),
    ("mock_korean",         "모의고사 국어 등급       (예: 4)",             "4"),
    ("mock_english",        "모의고사 영어 등급       (예: 3)",             "3"),
    ("mock_inquiry",        "모의고사 탐구 등급       (예: 4)",             "4"),
    ("interview_confidence","면접 자신감              (상/중/하)",          "중"),
    ("preferred_dept",      "희망 학과               (예: 사회복지학과)",   "사회복지 또는 상담 관련"),
    ("extra_condition",     "추가 조건               (예: 부산권 통학 가능)","부산권 통학 가능"),
]

SAMPLE_STUDENT: dict[str, str] = {
    "gpa_average":          "4.2",
    "korean_grade":         "4",
    "english_grade":        "4",
    "social_grade":         "3",
    "volunteer_hours":      "40",
    "welfare_activity":     "지역아동센터 봉사, 또래상담 동아리, 청소년 상담 동아리",
    "mock_korean":          "4",
    "mock_english":         "3",
    "mock_inquiry":         "4",
    "interview_confidence": "중",
    "preferred_dept":       "사회복지 또는 상담 관련",
    "extra_condition":      "부산권 통학 가능",
}


def collect_student_info_interactive() -> dict[str, str]:
    print("\n" + "=" * 60)
    print("  학생 정보 입력  (Enter 키 → 기본값 사용)")
    print("=" * 60)
    info: dict[str, str] = {}
    for key, label, default in FIELDS:
        raw = input(f"  {label}\n  [{default}] > ").strip()
        info[key] = raw if raw else default
    return info


def format_student_info(info: dict[str, str]) -> str:
    return (
        "=== 학생 정보 ===\n"
        f"내신 평균: {info['gpa_average']}등급\n"
        f"과목별 내신: 국어 {info['korean_grade']}등급 / 영어 {info['english_grade']}등급 / 사회 {info['social_grade']}등급\n"
        f"봉사 시간: {info['volunteer_hours']}시간\n"
        f"복지·상담 관련 활동: {info['welfare_activity']}\n"
        f"모의고사: 국어 {info['mock_korean']}등급 / 영어 {info['mock_english']}등급 / 탐구 {info['mock_inquiry']}등급\n"
        f"면접 자신감: {info['interview_confidence']}\n"
        f"희망 학과: {info['preferred_dept']}\n"
        f"추가 조건: {info['extra_condition']}"
    )


# ── 사용자 메시지 조립 ────────────────────────────────────────────────────────

def build_user_message(data: dict[str, list[dict[str, str]]], info: dict[str, str]) -> str:
    db_ctx      = build_db_context(data)
    student_ctx = format_student_info(info)
    request     = "위 학생 정보와 입시 데이터베이스를 바탕으로 부산권 4년제 대학의 사회복지·상담 관련 학과에 대한 수시·정시 지원 전략을 상세히 안내해 주세요."
    return f"{db_ctx}\n{student_ctx}\n\n{request}"


# ── API 호출 (스트리밍) ───────────────────────────────────────────────────────

def run_counseling(system_prompt: str, user_message: str) -> str:
    client = OpenAI()

    print("\n" + "=" * 60)
    print("  상담 결과 생성 중  (스트리밍 출력)")
    print("=" * 60 + "\n")

    chunks: list[str] = []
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
        print(text, end="", flush=True)
        chunks.append(text)

    print("\n")
    return "".join(chunks)


# ── 결과 저장 ─────────────────────────────────────────────────────────────────

def save_result(result: str, info: dict[str, str]) -> Path:
    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = OUTPUTS_DIR / f"counseling_result_{ts}.md"

    header = "\n".join([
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


# ── 메인 ──────────────────────────────────────────────────────────────────────

def main() -> None:
    interactive = "--input" in sys.argv

    print("\n부산권 복지·상담 입시 길잡이")
    print("=" * 60)

    if interactive:
        student_info = collect_student_info_interactive()
    else:
        student_info = SAMPLE_STUDENT
        print("[샘플 학생 데이터 사용]  (직접 입력하려면 --input 옵션을 추가하세요)\n")
        print(format_student_info(student_info))

    print("\n데이터 로딩 중...")
    data          = load_all_data()
    system_prompt = load_system_prompt()
    print("  CSV 데이터 로드 완료")
    print("  시스템 프롬프트 로드 완료")

    user_message = build_user_message(data, student_info)
    result       = run_counseling(system_prompt, user_message)

    out_path = save_result(result, student_info)
    print(f"상담 결과 저장 완료: {out_path}")


if __name__ == "__main__":
    main()
