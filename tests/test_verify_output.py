import importlib.util
from pathlib import Path
from unittest.mock import patch


_MODULE_PATH = Path(__file__).parents[1] / "PDFMathTranslate" / "scripts" / "verify_output.py"
_SPEC = importlib.util.spec_from_file_location("verify_output", _MODULE_PATH)
verify_output = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(verify_output)


def test_run_cmd_handles_missing_executable():
    stdout, stderr, returncode = verify_output.run_cmd(["missing-pdf-tool"])
    assert stdout == ""
    assert "missing-pdf-tool" in stderr
    assert returncode != 0


def test_check_pdf_validity_rejects_missing_page_metadata(tmp_path):
    with patch.object(verify_output, "run_cmd", return_value=("Title: output\n", "", 0)):
        result = verify_output.check_pdf_validity(tmp_path / "output.pdf")

    assert result == {
        "check": "pdf_validity",
        "status": "FAIL",
        "detail": "Could not extract page count",
    }


def test_check_pdf_validity_rejects_malformed_page_metadata(tmp_path):
    with patch.object(verify_output, "run_cmd", return_value=("Pages: not-a-number\n", "", 0)):
        result = verify_output.check_pdf_validity(tmp_path / "output.pdf")

    assert result["status"] == "FAIL"
    assert "Invalid page count" in result["detail"]


def test_compare_page_counts_warns_when_metadata_is_missing(tmp_path):
    responses = [("Title: original\n", "", 0), ("Title: translated\n", "", 0)]
    with patch.object(verify_output, "run_cmd", side_effect=responses):
        result = verify_output.compare_page_counts(
            tmp_path / "original.pdf", tmp_path / "translated.pdf"
        )

    assert result == {
        "check": "page_count",
        "status": "WARN",
        "detail": "Could not extract page counts",
    }


def test_compare_page_counts_warns_on_different_counts(tmp_path):
    responses = [("Pages: 1\n", "", 0), ("Pages: 2\n", "", 0)]
    with patch.object(verify_output, "run_cmd", side_effect=responses):
        result = verify_output.compare_page_counts(
            tmp_path / "original.pdf", tmp_path / "translated.pdf"
        )

    assert result["status"] == "WARN"
    assert result["detail"] == "Original 1 vs Translated 2"


def test_validate_translation_counts_invalid_pdf_as_failure(tmp_path):
    translated = tmp_path / "translated.pdf"
    translated.write_bytes(b"x" * 1024)

    with patch.object(verify_output, "run_cmd", return_value=("Title: output\n", "", 0)):
        report = verify_output.validate_translation("", str(translated))

    assert report["summary"]["FAIL"] >= 1
    assert any(
        check["check"] == "pdf_validity" and check["status"] == "FAIL"
        for check in report["checks"]
    )


def test_check_file_exists_boundary_is_1024_bytes(tmp_path):
    output = tmp_path / "output.pdf"
    output.write_bytes(b"x" * 1024)
    assert verify_output.check_file_exists(output)["status"] == "PASS"

    output.write_bytes(b"x" * 1023)
    assert verify_output.check_file_exists(output)["status"] == "FAIL"


def test_validate_translation_omits_page_comparison_without_original(tmp_path):
    report = verify_output.validate_translation("", str(tmp_path / "missing.pdf"))
    assert all(check["check"] != "page_count" for check in report["checks"])
