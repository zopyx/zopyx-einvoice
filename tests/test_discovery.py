"""Tests für die Dateiauswahl."""

from __future__ import annotations

from pathlib import Path

import pytest

from zopyx_einvoice.discovery import NoFilesFound, collect, format_path, is_supported


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = tmp_path / "belege"
    (root / "2026" / "04").mkdir(parents=True)
    (root / "2026" / "05").mkdir(parents=True)
    (root / "RE-1.xml").write_text("<x/>")
    (root / "RE-2.PDF").write_text("%PDF")
    (root / "notiz.txt").write_text("ignorieren")
    (root / ".versteckt.xml").write_text("<x/>")
    (root / "2026" / "04" / "RE-3.pdf").write_text("%PDF")
    (root / "2026" / "05" / "RE-4.xml").write_text("<x/>")
    return root


def test_supported_suffixes() -> None:
    assert is_supported(Path("a.pdf"))
    assert is_supported(Path("a.XML"))
    assert not is_supported(Path("a.txt"))


def test_collect_directory_non_recursive(tree: Path) -> None:
    files = collect([str(tree)])
    names = [f.name for f in files]
    assert names == ["RE-1.xml", "RE-2.PDF"]


def test_collect_recursive_sorted_and_skips_hidden(tree: Path) -> None:
    files = collect([str(tree)], recursive=True)
    relative = [f.relative_to(tree).as_posix() for f in files]
    # aufsteigend nach Elternpfad, dann Dateiname
    assert relative == ["RE-1.xml", "RE-2.PDF", "2026/04/RE-3.pdf", "2026/05/RE-4.xml"]


def test_collect_mixes_files_and_dirs_without_duplicates(tree: Path) -> None:
    files = collect([str(tree), str(tree / "RE-1.xml")])
    assert [f.name for f in files] == ["RE-1.xml", "RE-2.PDF"]


def test_collect_relative_paths(tree: Path) -> None:
    files = collect(["RE-1.xml"], cwd=tree)
    assert files[0] == tree / "RE-1.xml"


def test_collect_raises_when_nothing_found(tmp_path: Path) -> None:
    empty = tmp_path / "leer"
    empty.mkdir()
    with pytest.raises(NoFilesFound, match="keine PDF- oder XML-Dateien"):
        collect([str(empty)])


def test_collect_reports_missing_paths(tmp_path: Path) -> None:
    with pytest.raises(NoFilesFound, match="nicht gefunden"):
        collect([str(tmp_path / "gibtsnicht.pdf")])


def test_format_path_relative(tree: Path) -> None:
    assert format_path(tree / "RE-1.xml", tree) == "RE-1.xml"
    assert format_path(tree / "2026" / "04" / "RE-3.pdf", tree) == "2026/04/RE-3.pdf"


def test_format_path_outside_base(tree: Path, tmp_path: Path) -> None:
    unrelated = tmp_path / "anders"
    unrelated.mkdir()
    shortened = format_path(tree / "RE-1.xml", unrelated)
    assert shortened.endswith("belege/RE-1.xml")


def test_format_path_shortens_long_paths(tmp_path: Path) -> None:
    deep = tmp_path
    for part in ("a-sehr-langer-ordnername", "noch-einer", "und-noch-einer", "final"):
        deep = deep / part
    text = format_path(deep / "Rechnung-2026-0001.pdf", tmp_path)
    assert text.startswith("…/")
    assert text.endswith("Rechnung-2026-0001.pdf")
    assert len(text) <= 60
