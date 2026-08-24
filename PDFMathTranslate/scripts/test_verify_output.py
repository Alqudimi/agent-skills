from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch

MODULE_PATH = Path(__file__).with_name("verify_output.py")
SPEC = importlib.util.spec_from_file_location("verify_output", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
verify_output = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify_output)


def test_run_cmd_passes_bounded_timeout_and_check_flag() -> None:
    completed = subprocess.CompletedProcess(
        ["pdfinfo", "file.pdf"], 0, "Pages: 1\n", ""
    )
    with patch.object(verify_output.subprocess, "run", return_value=completed) as run:
        assert verify_output.run_cmd(["pdfinfo", "file.pdf"]) == ("Pages: 1\n", "", 0)

    run.assert_called_once_with(
        ["pdfinfo", "file.pdf"],
        capture_output=True,
        text=True,
        timeout=verify_output.COMMAND_TIMEOUT_SECONDS,
        check=False,
    )


def test_run_cmd_converts_missing_command_to_diagnostic() -> None:
    with patch.object(
        verify_output.subprocess,
        "run",
        side_effect=FileNotFoundError(2, "missing", "pdfinfo"),
    ):
        stdout, stderr, returncode = verify_output.run_cmd(["pdfinfo", "file.pdf"])

    assert stdout == ""
    assert "command not found: pdfinfo" == stderr
    assert returncode == 127


def test_run_cmd_converts_timeout_to_diagnostic() -> None:
    with patch.object(
        verify_output.subprocess,
        "run",
        side_effect=subprocess.TimeoutExpired(["pdftotext", "file.pdf", "-"], 30),
    ):
        stdout, stderr, returncode = verify_output.run_cmd(
            ["pdftotext", "file.pdf", "-"]
        )

    assert stdout == ""
    assert stderr == "command timed out after 30s"
    assert returncode == 124


def test_pdf_validity_reports_missing_pdfinfo_instead_of_crashing() -> None:
    with patch.object(
        verify_output, "run_cmd", return_value=("", "command not found: pdfinfo", 127)
    ):
        result = verify_output.check_pdf_validity(Path("missing.pdf"))

    assert result == {
        "check": "pdf_validity",
        "status": "FAIL",
        "detail": "command not found: pdfinfo",
    }


def test_translation_validation_stays_structured_when_tool_times_out() -> None:
    command = Mock(return_value=("", "command timed out after 30s", 124))
    with patch.object(verify_output, "run_cmd", command):
        report = verify_output.validate_translation(
            "/nonexistent/original.pdf", "translated.pdf"
        )

    assert report["summary"]["FAIL"] == 2
    assert report["checks"][1]["status"] == "FAIL"
    assert report["checks"][1]["detail"] == "command timed out after 30s"
    assert command.call_count == 3
