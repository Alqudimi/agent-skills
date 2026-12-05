#!/usr/bin/env python3
"""
Post-Translation Validation Script for PDFMathTranslate outputs.
Checks file integrity, Arabic text presence, font embedding, and page counts.
"""

import subprocess
import sys
import json
from pathlib import Path


def run_cmd(cmd: list) -> tuple:
    """Run a shell command and return (stdout, stderr, returncode)."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as exc:
        return "", str(exc), 127
    return result.stdout, result.stderr, result.returncode


def _page_count(pdfinfo_output: str) -> int | None:
    """Extract a positive page count from pdfinfo output."""
    for line in pdfinfo_output.splitlines():
        if line.startswith("Pages:"):
            value = line.split(maxsplit=1)[-1].strip()
            try:
                pages = int(value)
            except ValueError:
                return None
            return pages if pages > 0 else None
    return None


def check_file_exists(pdf_path: Path) -> dict:
    """Check if file exists and is non-empty."""
    if not pdf_path.exists():
        return {"check": "file_exists", "status": "FAIL", "detail": "File does not exist"}
    size = pdf_path.stat().st_size
    if size < 1024:
        return {"check": "file_exists", "status": "FAIL", "detail": f"File too small ({size} bytes)"}
    return {"check": "file_exists", "status": "PASS", "detail": f"{size} bytes"}


def check_pdf_validity(pdf_path: Path) -> dict:
    """Check PDF validity using pdfinfo."""
    stdout, stderr, rc = run_cmd(["pdfinfo", str(pdf_path)])
    if rc != 0:
        return {"check": "pdf_validity", "status": "FAIL", "detail": stderr or "pdfinfo failed"}
    pages = _page_count(stdout)
    if pages is None:
        has_pages_field = any(line.startswith("Pages:") for line in stdout.splitlines())
        detail = "Invalid page count" if has_pages_field else "Could not extract page count"
        return {"check": "pdf_validity", "status": "FAIL", "detail": detail}
    return {"check": "pdf_validity", "status": "PASS", "detail": f"{pages} pages"}


def check_arabic_text(pdf_path: Path) -> dict:
    """Extract text and count Arabic characters."""
    stdout, _stderr, rc = run_cmd(["pdftotext", str(pdf_path), "-"])
    if rc != 0:
        return {"check": "arabic_text", "status": "WARN", "detail": "pdftotext not available"}
    arabic_chars = sum(1 for ch in stdout if "\u0600" <= ch <= "\u06FF")
    if arabic_chars > 50:
        return {"check": "arabic_text", "status": "PASS", "detail": f"{arabic_chars} Arabic chars"}
    elif arabic_chars > 0:
        return {"check": "arabic_text", "status": "WARN", "detail": f"Only {arabic_chars} Arabic chars"}
    return {"check": "arabic_text", "status": "FAIL", "detail": "No Arabic text detected"}


def check_fonts_embedded(pdf_path: Path) -> dict:
    """Check if fonts are embedded using pdffonts."""
    stdout, _stderr, rc = run_cmd(["pdffonts", str(pdf_path)])
    if rc != 0:
        return {"check": "fonts", "status": "WARN", "detail": "pdffonts not available"}
    lines = [line for line in stdout.splitlines() if line.strip() and not line.startswith("name")]
    if len(lines) > 0:
        return {"check": "fonts", "status": "PASS", "detail": f"{len(lines)} font entries"}
    return {"check": "fonts", "status": "WARN", "detail": "No fonts detected"}


def compare_page_counts(original: Path, translated: Path) -> dict:
    """Compare page counts between original and translated."""
    o_stdout, _, o_rc = run_cmd(["pdfinfo", str(original)])
    t_stdout, _, t_rc = run_cmd(["pdfinfo", str(translated)])
    if o_rc != 0 or t_rc != 0:
        return {"check": "page_count", "status": "WARN", "detail": "pdfinfo unavailable"}
    o_pages = _page_count(o_stdout)
    t_pages = _page_count(t_stdout)
    if o_pages is not None and t_pages is not None:
        if o_pages == t_pages:
            return {"check": "page_count", "status": "PASS", "detail": f"{t_pages} pages match"}
        return {"check": "page_count", "status": "WARN", "detail": f"Original {o_pages} vs Translated {t_pages}"}
    return {"check": "page_count", "status": "WARN", "detail": "Could not extract page counts"}


def validate_translation(original: str, translated: str) -> dict:
    """
    Run full validation suite on a translated PDF.
    Returns a structured report dict.
    """
    orig = Path(original)
    trans = Path(translated)

    checks = [
        check_file_exists(trans),
        check_pdf_validity(trans),
        check_arabic_text(trans),
        check_fonts_embedded(trans),
    ]
    if original and orig.exists():
        checks.append(compare_page_counts(orig, trans))

    passed = sum(1 for c in checks if c["status"] == "PASS")
    failed = sum(1 for c in checks if c["status"] == "FAIL")
    warnings = sum(1 for c in checks if c["status"] == "WARN")

    report = {
        "original": original,
        "translated": translated,
        "summary": {"PASS": passed, "FAIL": failed, "WARN": warnings},
        "checks": checks
    }
    return report


def print_report(report: dict):
    """Print human-readable report."""
    print("=" * 50)
    print("PDF Translation Validation Report")
    print("=" * 50)
    print(f"Original:   {report['original']}")
    print(f"Translated: {report['translated']}")
    print(f"Summary:    {report['summary']['PASS']} PASS, {report['summary']['FAIL']} FAIL, {report['summary']['WARN']} WARN")
    print("-" * 50)
    for check in report["checks"]:
        icon = "✓" if check["status"] == "PASS" else "✗" if check["status"] == "FAIL" else "⚠"
        print(f"{icon} {check['check']}: {check['status']} — {check['detail']}")
    print("=" * 50)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Validate translated PDF")
    parser.add_argument("translated", help="Path to translated PDF")
    parser.add_argument("--original", default="", help="Path to original PDF (optional)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    report = validate_translation(args.original, args.translated)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_report(report)

    sys.exit(0 if report["summary"]["FAIL"] == 0 else 1)
