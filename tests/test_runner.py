"""Tests für die asynchrone Ausführung von ``einvoice info``/``validate``."""

from __future__ import annotations

import asyncio
import stat
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from zopyx_einvoice import runner
from zopyx_einvoice.models import FileResult, Status

#: Erstaufruf je Kommando scheitert wie bei einer iCloud-dataless-Datei.
LOCK_SOURCE = '''#!__PYTHON__
"""Fake-Binary: erster Aufruf je Kommando endet mit iCloud-Fehler."""
import json
import sys
from pathlib import Path

command = sys.argv[1]
state = Path(__file__).with_name("attempts-" + command + ".txt")
attempt = int(state.read_text(encoding="utf-8")) + 1 if state.exists() else 1
state.write_text(str(attempt), encoding="utf-8")
if attempt == 1:
    print("resource deadlock avoided", file=sys.stderr)
    sys.exit(1)
payload = {"file": Path(sys.argv[-1]).name}
if command == "info":
    payload["invoice"] = {"number": "RE-1", "totals": {"grand_total": "119.00"}}
else:
    payload["valid"] = True
    payload["violations"] = []
print(json.dumps(payload))
'''

#: Jeder Aufruf scheitert dauerhaft mit dem iCloud-Marker.
DEADLOCK_SOURCE = """#!__PYTHON__
import sys

print("resource deadlock avoided", file=sys.stderr)
sys.exit(1)
"""

#: Das Binary schweigt vollständig.
SILENT_SOURCE = """#!__PYTHON__
import sys

sys.exit(0)
"""

#: Meldet einen Fehler, der wie eine leere Ausgabe aussieht.
EMPTY_ERROR_SOURCE = """#!__PYTHON__
import json

print(json.dumps({"error": "keine Ausgabe von einvoice"}))
"""


def _script(verzeichnis: Path, name: str, quelle: str) -> Path:
    """Legt ein ausführbares Fake-Skript ab."""
    datei = verzeichnis / name
    datei.write_text(quelle.replace("__PYTHON__", sys.executable), encoding="utf-8")
    datei.chmod(datei.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return datei


def _offline_materialize(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Ersetzt ``_materialize`` durch eine No-Op-Variante und protokolliert Aufrufe."""
    aufrufe: list[Path] = []

    def fake(path: Path) -> bool:
        aufrufe.append(path)
        return True

    monkeypatch.setattr(runner, "_materialize", fake)
    return aufrufe


class TestParseJson:
    """Robustes Parsen der einvoice-Ausgaben."""

    @pytest.mark.parametrize(
        ("text", "erwartet"),
        [
            ("", None),
            ("   \n", None),
            ('{"a": 1}', {"a": 1}),
            ('Warnung: unbekannt\n{"a": 1}\n', {"a": 1}),
            ("kein json", None),
            ("}", None),
            ('{"kaputt"', None),
            ('{"a": }', None),
            ("[1, 2]", None),
            ("null", None),
        ],
    )
    def test_faelle(self, text: str, erwartet: dict | None) -> None:
        assert runner._parse_json(text) == erwartet


class TestCommandOutput:
    """Textzusammenfassung der Prozessausgabe."""

    def test_stdout_hat_vorrang(self) -> None:
        out = runner.CommandOutput(returncode=0, stdout="  inhalt \n", stderr="fehler")
        assert out.text == "inhalt"

    def test_stderr_fallback(self) -> None:
        out = runner.CommandOutput(returncode=1, stdout="", stderr=" fehler ")
        assert out.text == "fehler"


class TestInvoke:
    """Wiederholung bei nicht-materialisierten Dateien."""

    def test_wiederholung_nach_deadlock(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        binary = _script(tmp_path, "einvoice", LOCK_SOURCE)
        datei = tmp_path / "rechnung.xml"
        datei.write_text("<x/>", encoding="utf-8")
        aufrufe = _offline_materialize(monkeypatch)

        out, data = asyncio.run(runner._invoke(str(binary), ("info", "--format", "json"), datei))

        assert out.returncode == 0
        assert data == {
            "file": "rechnung.xml",
            "invoice": {"number": "RE-1", "totals": {"grand_total": "119.00"}},
        }
        assert aufrufe == [datei]

    def test_erschoepfte_versuche(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        binary = _script(tmp_path, "einvoice", DEADLOCK_SOURCE)
        datei = tmp_path / "rechnung.xml"
        datei.write_text("<x/>", encoding="utf-8")
        aufrufe = _offline_materialize(monkeypatch)

        out, data = asyncio.run(
            runner._invoke(str(binary), ("validate", "--format", "json"), datei)
        )

        assert data is None
        assert out.returncode == 1
        assert "resource deadlock avoided" in out.stderr
        assert len(aufrufe) == runner._MAX_ATTEMPTS - 1

    def test_ohne_marker_keine_wiederholung(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        binary = _script(tmp_path, "einvoice", SILENT_SOURCE)
        datei = tmp_path / "rechnung.xml"
        datei.write_text("<x/>", encoding="utf-8")
        aufrufe = _offline_materialize(monkeypatch)

        out, data = asyncio.run(runner._invoke(str(binary), ("info", "--format", "json"), datei))

        assert out.returncode == 0
        assert data is None
        assert aufrufe == []


class TestMaterialize:
    """Anforderung dataless Dateien über ``brctl``."""

    def test_ruft_brctl_auf(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        gesehen: list[list[str]] = []

        def fake_run(argv, **kwargs):
            gesehen.append(list(argv))
            return SimpleNamespace(returncode=0)

        monkeypatch.setattr(runner.subprocess, "run", fake_run)
        monkeypatch.setattr(runner, "wait_for_readable", lambda path, timeout=None: True)
        assert runner._materialize(tmp_path / "a.xml") is True
        assert gesehen[0][:2] == ["brctl", "download"]

    def test_fehler_wird_unterdrueckt(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        def boom(*args, **kwargs):
            raise FileNotFoundError("brctl fehlt")

        monkeypatch.setattr(runner.subprocess, "run", boom)
        monkeypatch.setattr(runner, "wait_for_readable", lambda path, timeout=None: False)
        assert runner._materialize(tmp_path / "a.xml") is False


class TestCheckFile:
    """Einzeldateiprüfung inklusive Sonderfällen."""

    def test_erholung_nach_deadlock(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        binary = _script(tmp_path, "einvoice", LOCK_SOURCE)
        datei = tmp_path / "rechnung.xml"
        datei.write_text("<x/>", encoding="utf-8")
        _offline_materialize(monkeypatch)

        ergebnis = asyncio.run(runner.check_file(str(binary), datei))

        assert ergebnis.status is Status.VALID
        assert ergebnis.facts.number == "RE-1"

    def test_beide_aufrufe_ohne_ausgabe(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        binary = _script(tmp_path, "einvoice", SILENT_SOURCE)
        datei = tmp_path / "rechnung.xml"
        datei.write_text("<x/>", encoding="utf-8")
        _offline_materialize(monkeypatch)

        ergebnis = asyncio.run(runner.check_file(str(binary), datei))

        assert ergebnis.status is Status.ERROR
        assert ergebnis.error == "keine Ausgabe von einvoice"

    def test_dauerhafter_deadlock_nutzt_stderr(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        binary = _script(tmp_path, "einvoice", DEADLOCK_SOURCE)
        datei = tmp_path / "rechnung.xml"
        datei.write_text("<x/>", encoding="utf-8")
        _offline_materialize(monkeypatch)

        ergebnis = asyncio.run(runner.check_file(str(binary), datei))

        assert ergebnis.status is Status.ERROR
        assert "resource deadlock avoided" in ergebnis.error

    def test_leere_ausgabe_wird_durch_rohtext_ersetzt(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        binary = _script(tmp_path, "einvoice", EMPTY_ERROR_SOURCE)
        datei = tmp_path / "rechnung.xml"
        datei.write_text("<x/>", encoding="utf-8")
        _offline_materialize(monkeypatch)

        ergebnis = asyncio.run(runner.check_file(str(binary), datei))

        assert ergebnis.status is Status.ERROR
        assert ergebnis.error.startswith("{")
        assert "keine Ausgabe" in ergebnis.error


def _fake_check_factory(verzoegerung: bool = True):
    """Liefert eine async-Ersatzimplementierung von ``check_file``."""

    async def fake_check(binary: str, path: Path) -> FileResult:
        if verzoegerung:
            await asyncio.sleep((4 - int(path.stem)) * 0.01)
        return FileResult(path=path, status=Status.VALID)

    return fake_check


class TestCheckFiles:
    """Parallele Prüfung mehrerer Dateien."""

    def test_reihenfolge_bleibt_erhalten(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setattr(runner, "check_file", _fake_check_factory())
        pfade = [tmp_path / f"{i}.xml" for i in range(4)]

        ergebnisse = asyncio.run(runner.check_files("fake", pfade, jobs=2))

        assert [r.path for r in ergebnisse] == pfade

    def test_jobs_null_wird_auf_eins_gesetzt(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setattr(runner, "check_file", _fake_check_factory(False))
        pfade = [tmp_path / f"{i}.xml" for i in range(3)]
        gesehen: list[Path] = []

        def on_done(ergebnis: FileResult) -> None:
            gesehen.append(ergebnis.path)

        ergebnisse = asyncio.run(runner.check_files("fake", pfade, jobs=0, on_done=on_done))

        assert [r.path for r in ergebnisse] == pfade
        assert sorted(gesehen) == sorted(pfade)

    def test_asynchroner_callback(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setattr(runner, "check_file", _fake_check_factory(False))
        pfade = [tmp_path / f"{i}.xml" for i in range(3)]
        gesehen: list[Path] = []

        async def on_done(ergebnis: FileResult) -> None:
            await asyncio.sleep(0)
            gesehen.append(ergebnis.path)

        ergebnisse = asyncio.run(runner.check_files("fake", pfade, jobs=1, on_done=on_done))

        assert [r.path for r in ergebnisse] == pfade
        assert sorted(gesehen) == sorted(pfade)

    def test_leere_liste(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(runner, "check_file", _fake_check_factory(False))
        assert asyncio.run(runner.check_files("fake", [])) == []


class TestCheckFilesSync:
    """Synchrone Hülle."""

    def test_liefert_ergebnisse_in_eingabereihenfolge(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setattr(runner, "check_file", _fake_check_factory())
        pfade = [tmp_path / f"{i}.xml" for i in range(3)]

        ergebnisse = runner.check_files_sync("fake", pfade, jobs=2)

        assert [r.path for r in ergebnisse] == pfade
        assert all(r.status is Status.VALID for r in ergebnisse)
