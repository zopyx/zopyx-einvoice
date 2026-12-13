"""Integrationstests gegen eine echte einvoice-Binary."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from zopyx_einvoice.einvoice_bin import find
from zopyx_einvoice.models import Status
from zopyx_einvoice.runner import check_files_sync

pytestmark = pytest.mark.integration

DATA = Path(__file__).parent / "data"


@pytest.fixture(scope="module")
def binary() -> str:
    found = find()
    if found is None:
        pytest.skip("einvoice-Binary nicht verfügbar")
    return str(found.path)


def test_valid_xrechnung_passes(binary: str) -> None:
    results = check_files_sync(binary, [DATA / "xrechnung_valid.xml"])
    result = results[0]
    assert result.status is Status.VALID, result.error or result.violations
    assert result.facts.number == "RE-2026-0001"
    assert result.facts.grand_total.startswith("119")
    assert result.facts.profile.startswith("XRechnung")


def test_pdf_without_embedded_xml(binary: str, tmp_path: Path) -> None:
    pdf = tmp_path / "scan.pdf"
    shutil.copy2(DATA / "plain.pdf", pdf)
    results = check_files_sync(binary, [pdf])
    assert results[0].status is Status.NOT_ZUGFERD
    assert "no embedded files" in results[0].error


def test_broken_xml_reports_error(binary: str, tmp_path: Path) -> None:
    broken = tmp_path / "kaputt.xml"
    broken.write_text("<Invoice><cbc:ID>", encoding="utf-8")
    results = check_files_sync(binary, [broken])
    assert results[0].status is Status.ERROR
    assert results[0].error


def test_parallel_check_mixed_directory(binary: str, tmp_path: Path) -> None:
    shutil.copy2(DATA / "xrechnung_valid.xml", tmp_path / "a.xml")
    shutil.copy2(DATA / "plain.pdf", tmp_path / "b.pdf")
    results = check_files_sync(binary, sorted(tmp_path.glob("*")), jobs=4)
    assert [r.status for r in results] == [Status.VALID, Status.NOT_ZUGFERD]
