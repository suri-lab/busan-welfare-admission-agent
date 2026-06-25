"""
PDF 텍스트 추출 스크립트
data/raw_pdfs/ 의 모든 PDF를 읽어 data/extracted_text/ 에 페이지 번호 포함 TXT로 저장.
원본 PDF는 읽기 전용으로만 접근하며 절대 수정하지 않습니다.
"""

import sys
from pathlib import Path

try:
    import pdfplumber
except ImportError:
    print("[오류] pdfplumber 가 설치되지 않았습니다.")
    print("       pip install pdfplumber  를 실행한 뒤 다시 시도하세요.")
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = ROOT / "data" / "raw_pdfs"
OUTPUT_DIR = ROOT / "data" / "extracted_text"

PAGE_SEPARATOR = "=" * 10


def extract_pdf(pdf_path: Path, output_dir: Path) -> None:
    output_path = output_dir / (pdf_path.stem + ".txt")

    with pdfplumber.open(pdf_path) as pdf:
        total = len(pdf.pages)
        lines: list[str] = []

        for i, page in enumerate(pdf.pages, start=1):
            lines.append(f"{PAGE_SEPARATOR} PAGE {i} / {total} {PAGE_SEPARATOR}")
            text = page.extract_text()
            lines.append(text.strip() if text else "(텍스트 없음 — 이미지 페이지일 수 있습니다)")
            lines.append("")  # 빈 줄로 페이지 간 간격 추가

    output_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  저장 완료: {output_path.name}  ({total}페이지)")


def main() -> None:
    if not INPUT_DIR.exists():
        print(f"[오류] 입력 폴더가 없습니다: {INPUT_DIR}")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pdf_files = sorted(INPUT_DIR.glob("*.pdf"))
    if not pdf_files:
        print(f"[경고] {INPUT_DIR} 에 PDF 파일이 없습니다.")
        return

    print(f"PDF {len(pdf_files)}개 추출 시작 → {OUTPUT_DIR}\n")
    for pdf_path in pdf_files:
        print(f"  처리 중: {pdf_path.name}")
        try:
            extract_pdf(pdf_path, OUTPUT_DIR)
        except Exception as exc:
            print(f"  [실패] {pdf_path.name}: {exc}")

    print("\n완료.")


if __name__ == "__main__":
    main()
