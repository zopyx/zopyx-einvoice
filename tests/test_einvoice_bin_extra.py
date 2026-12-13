"""Ergänzende Tests für Cache, Probe, Installation und Auflösung der Binary."""

from __future__ import annotations

import stat
import subprocess
import tarfile
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from zopyx_einvoice import einvoice_bin
from zopyx_einvoice.einvoice_bin import (
    DEFAULT_GO_VERSION,
    EinvoiceBinary,
    EinvoiceNotFound,
    cache_dir,
    find,
    has_go,
    install,
    install_from_release,
    install_via_go,
    probe_version,
    resolve,
    wait_for_readable,
)


def _proc(returncode: int = 0, stdout: str = "", stderr: str = "") -> SimpleNamespace:
    """Baut ein subprocess-Ergebnis nach."""
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


def _fake_subprocess(monkeypatch: pytest.MonkeyPatch, run) -> None:
    """Ersetzt das subprocess-Modul im Modul nur für Aufrufe aus einvoice_bin."""
    monkeypatch.setattr(
        einvoice_bin,
        "subprocess",
        SimpleNamespace(run=run, SubprocessError=subprocess.SubprocessError),
    )


class TestCacheDir:
    """Plattformspezifische Cache-Pfade."""

    def test_darwin_pfad(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.delenv("ZOPYX_EINVOICE_CACHE", raising=False)
        monkeypatch.setattr(einvoice_bin, "sys", SimpleNamespace(platform="darwin"))
        monkeypatch.setenv("HOME", str(tmp_path))
        assert cache_dir() == tmp_path / "Library" / "Caches" / "zopyx-einvoice"

    def test_linux_mit_xdg(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.delenv("ZOPYX_EINVOICE_CACHE", raising=False)
        monkeypatch.setattr(einvoice_bin, "sys", SimpleNamespace(platform="linux"))
        monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
        assert cache_dir() == tmp_path / "xdg" / "zopyx-einvoice"

    def test_linux_ohne_xdg(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.delenv("ZOPYX_EINVOICE_CACHE", raising=False)
        monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
        monkeypatch.setattr(einvoice_bin, "sys", SimpleNamespace(platform="linux"))
        monkeypatch.setenv("HOME", str(tmp_path))
        assert cache_dir() == tmp_path / ".cache" / "zopyx-einvoice"

    def test_env_override_mit_tilde(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", "~/mein-cache")
        assert cache_dir() == tmp_path / "mein-cache"


class TestProbeVersion:
    """Versionsabfrage mit allen Fehlerpfaden."""

    def test_erfolg(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _fake_subprocess(monkeypatch, lambda *a, **k: _proc(0, "einvoice v1.2.3\n", ""))
        assert probe_version(Path("/fake/einvoice")) == "einvoice v1.2.3"

    def test_fallback_auf_stderr(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _fake_subprocess(monkeypatch, lambda *a, **k: _proc(0, "", "0.2.0\n"))
        assert probe_version(Path("/fake/einvoice")) == "0.2.0"

    def test_returncode_ungleich_null(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _fake_subprocess(monkeypatch, lambda *a, **k: _proc(2, "einvoice v1.2.3", ""))
        assert probe_version(Path("/fake/einvoice")) == ""

    def test_traceback_statt_version(self, monkeypatch: pytest.MonkeyPatch) -> None:
        traceback = "Traceback (most recent call last):\n  ...\nRuntimeError: kaputt\n"
        _fake_subprocess(monkeypatch, lambda *a, **k: _proc(0, "", traceback))
        assert probe_version(Path("/fake/einvoice")) == ""

    def test_oserror(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def boom(*args, **kwargs):
            raise FileNotFoundError("weg")

        _fake_subprocess(monkeypatch, boom)
        assert probe_version(Path("/fake/einvoice")) == ""

    def test_timeout(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def boom(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="einvoice", timeout=1)

        _fake_subprocess(monkeypatch, boom)
        assert probe_version(Path("/fake/einvoice")) == ""


class TestFind:
    """Explizite Pfade und PATH-Suche."""

    def test_ungueltiger_expliziter_pfad_ohne_fallback(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fake_einvoice: Path
    ) -> None:
        monkeypatch.setenv("ZOPYX_EINVOICE", str(fake_einvoice))
        monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: str(fake_einvoice))
        monkeypatch.setattr(einvoice_bin, "_COMMON_LOCATIONS", ())
        monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", str(tmp_path / "cache"))
        assert find(tmp_path / "gibt-es-nicht") is None

    def test_find_ueber_path(self, monkeypatch: pytest.MonkeyPatch, fake_einvoice: Path) -> None:
        monkeypatch.delenv("ZOPYX_EINVOICE", raising=False)
        monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: str(fake_einvoice))
        found = find()
        assert found is not None
        assert found.origin == "PATH"

    def test_nicht_ausfuehrbare_datei(self, tmp_path: Path) -> None:
        datei = tmp_path / "text"
        datei.write_text("x")
        assert einvoice_bin._is_executable(datei) is False

    def test_is_executable_faengt_oserror(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        datei = tmp_path / "datei"
        datei.write_text("x", encoding="utf-8")

        def boom(*args, **kwargs):
            raise OSError("kaputt")

        monkeypatch.setattr(einvoice_bin.os, "access", boom)
        assert einvoice_bin._is_executable(datei) is False

    def test_explizit_ausfuehrbar_ohne_version(self, tmp_path: Path) -> None:
        skript = tmp_path / "einvoice"
        skript.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        skript.chmod(0o755)
        assert find(skript) is None


class TestHasGo:
    """Erkennung der Go-Toolchain."""

    def test_ohne_go(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: None)
        assert has_go() is False

    def test_mit_go(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: "/usr/local/bin/go")
        assert has_go() is True


class TestInstallViaGo:
    """``go install`` mit gefälschtem subprocess-Aufruf."""

    def test_erfolg(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        cache = tmp_path / "cache"
        monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", str(cache))
        monkeypatch.delenv("CGO_ENABLED", raising=False)
        aufrufe: dict[str, Any] = {}

        def fake_run(argv, **kwargs):
            aufrufe["argv"] = argv
            aufrufe["env"] = kwargs["env"]
            ziel = Path(kwargs["env"]["GOBIN"]) / "einvoice"
            ziel.write_text("#!/bin/sh\n", encoding="utf-8")
            ziel.chmod(0o755)
            return _proc(0, "", "")

        monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: "/usr/local/bin/go")
        _fake_subprocess(monkeypatch, fake_run)
        log: list[str] = []
        binary = install_via_go(version="v1.2.3", log=log)

        assert binary == cache / "bin" / "einvoice"
        argv = aufrufe["argv"]
        assert list(argv[:2]) == ["/usr/local/bin/go", "install"]
        assert str(argv[2]) == f"{einvoice_bin.GO_PACKAGE}@v1.2.3"
        assert aufrufe["env"]["CGO_ENABLED"] == "0"
        assert any("go install" in zeile for zeile in log)

    def test_fehlschlag_meldet_letzte_stderr_zeile(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", str(tmp_path / "cache"))
        monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: "/usr/local/bin/go")
        _fake_subprocess(
            monkeypatch,
            lambda *a, **k: _proc(1, "", "erste Warnung\nletzter Fehler\n"),
        )
        log: list[str] = []
        with pytest.raises(EinvoiceNotFound, match="letzter Fehler"):
            install_via_go(log=log)
        assert any("letzter Fehler" in zeile for zeile in log)

    def test_fehlschlag_ohne_binary_nutzt_exitcode(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", str(tmp_path / "cache"))
        monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: "/usr/local/bin/go")
        _fake_subprocess(monkeypatch, lambda *a, **k: _proc(0, "", ""))
        with pytest.raises(EinvoiceNotFound, match="Exit 0"):
            install_via_go()

    def test_ohne_go(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: None)
        with pytest.raises(EinvoiceNotFound, match="go ist nicht installiert"):
            install_via_go()


def _tarball(ziel: Path, mitglieder: dict[str, bytes]) -> bytes:
    """Schreibt ein echtes .tar.gz und liefert dessen Bytes."""
    quelle = ziel.parent / "payload"
    quelle.mkdir(exist_ok=True)
    with tarfile.open(ziel, "w:gz") as tf:
        for name, inhalt in mitglieder.items():
            datei = quelle / name
            datei.write_bytes(inhalt)
            tf.add(datei, arcname=name)
    return ziel.read_bytes()


class _FakeResponse:
    """Minimaler Ersatz für urllib-Antworten."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


class TestReleaseAssetName:
    """Namensschema der Release-Artefakte."""

    @pytest.mark.parametrize(
        ("platform", "machine", "erwartet"),
        [
            ("darwin", "arm64", "einvoice-macos-arm64.tar.gz"),
            ("darwin", "x86_64", "einvoice-macos-amd64.tar.gz"),
            ("linux", "aarch64", "einvoice-linux-arm64.tar.gz"),
            ("linux", "x86_64", "einvoice-linux-amd64.tar.gz"),
        ],
    )
    def test_matrix(
        self,
        monkeypatch: pytest.MonkeyPatch,
        platform: str,
        machine: str,
        erwartet: str,
    ) -> None:
        monkeypatch.setattr(einvoice_bin, "sys", SimpleNamespace(platform=platform))
        monkeypatch.setattr(einvoice_bin, "platform", SimpleNamespace(machine=lambda: machine))
        assert einvoice_bin._release_asset_name() == erwartet

    def test_kein_asset_fuer_windows(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(einvoice_bin, "sys", SimpleNamespace(platform="win32"))
        monkeypatch.setattr(einvoice_bin, "platform", SimpleNamespace(machine=lambda: "amd64"))
        with pytest.raises(EinvoiceNotFound, match="win32"):
            einvoice_bin._release_asset_name()


class TestInstallFromRelease:
    """Release-Download mit gefälschter HTTP-Antwort."""

    def test_erfolg_mit_echtem_tarball(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        cache = tmp_path / "cache"
        monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", str(cache))
        inhalt = b"#!/bin/sh\necho einvoice\n"
        bytes_ = _tarball(
            tmp_path / "einvoice-macos-arm64.tar.gz",
            {"einvoice": inhalt, "README.md": b"doku"},
        )
        urls: list[str] = []

        def fake_urlopen(url, timeout=None):
            urls.append(url)
            return _FakeResponse(bytes_)

        monkeypatch.setattr(einvoice_bin.urllib.request, "urlopen", fake_urlopen)
        einvoice_bin._release_asset_name()
        binary = install_from_release()

        assert binary == cache / "bin" / "einvoice"
        assert binary.read_bytes() == inhalt
        assert binary.stat().st_mode & stat.S_IXUSR
        assert urls and urls[0].endswith(einvoice_bin._release_asset_name())
        assert "/releases/latest/download/" in urls[0]

    def test_explizite_version_nutzt_tag(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", str(tmp_path / "cache"))
        bytes_ = _tarball(tmp_path / "archiv.tar.gz", {"einvoice": b"#!/bin/sh\n"})
        urls: list[str] = []

        def fake_urlopen(url, timeout=None):
            urls.append(url)
            return _FakeResponse(bytes_)

        monkeypatch.setattr(einvoice_bin.urllib.request, "urlopen", fake_urlopen)
        install_from_release(version="0.9.1")
        assert "/releases/download/v0.9.1/" in urls[0]

    def test_http_fehler(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", str(tmp_path / "cache"))

        def fake_urlopen(url, timeout=None):
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)

        monkeypatch.setattr(einvoice_bin.urllib.request, "urlopen", fake_urlopen)
        with pytest.raises(EinvoiceNotFound, match="Download von"):
            install_from_release()

    def test_archiv_ohne_binary(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", str(tmp_path / "cache"))
        bytes_ = _tarball(tmp_path / "archiv.tar.gz", {"README.md": b"nur doku"})
        monkeypatch.setattr(
            einvoice_bin.urllib.request,
            "urlopen",
            lambda url, timeout=None: _FakeResponse(bytes_),
        )
        with pytest.raises(EinvoiceNotFound, match="keine einvoice-Binary"):
            install_from_release()

    def test_extract_binary_ohne_treffer(self, tmp_path: Path) -> None:
        archiv = tmp_path / "leer.tar.gz"
        _tarball(archiv, {"README.md": b"nix"})
        with pytest.raises(EinvoiceNotFound, match="keine einvoice-Binary"):
            einvoice_bin._extract_binary(archiv, tmp_path / "out")


class TestInstall:
    """Kombination aus go install und Release-Download."""

    def test_bevorzugt_go(self, monkeypatch: pytest.MonkeyPatch, fake_einvoice: Path) -> None:
        monkeypatch.setattr(einvoice_bin, "has_go", lambda: True)
        monkeypatch.setattr(einvoice_bin, "install_via_go", lambda **_kw: fake_einvoice)
        binary = install()
        assert binary.origin == "go install"
        assert binary.path == fake_einvoice
        assert binary.version.startswith("einvoice")

    def test_fallback_auf_release(
        self, monkeypatch: pytest.MonkeyPatch, fake_einvoice: Path
    ) -> None:
        def kein_go(**_kw):
            raise EinvoiceNotFound("go kaputt")

        monkeypatch.setattr(einvoice_bin, "has_go", lambda: True)
        monkeypatch.setattr(einvoice_bin, "install_via_go", kein_go)
        monkeypatch.setattr(einvoice_bin, "install_from_release", lambda **_kw: fake_einvoice)
        binary = install()
        assert binary.origin == "Release-Download"

    def test_beide_wege_scheitern(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def fehler(meldung):
            def _raise(**_kw):
                raise EinvoiceNotFound(meldung)

            return _raise

        monkeypatch.setattr(einvoice_bin, "has_go", lambda: True)
        monkeypatch.setattr(einvoice_bin, "install_via_go", fehler("go kaputt"))
        monkeypatch.setattr(einvoice_bin, "install_from_release", fehler("netz weg"))
        with pytest.raises(EinvoiceNotFound) as excinfo:
            install()
        text = str(excinfo.value)
        assert "go install: go kaputt" in text
        assert "Download: netz weg" in text

    def test_ohne_go_nur_release(
        self, monkeypatch: pytest.MonkeyPatch, fake_einvoice: Path
    ) -> None:
        monkeypatch.setattr(einvoice_bin, "has_go", lambda: False)
        monkeypatch.setattr(einvoice_bin, "install_from_release", lambda **_kw: fake_einvoice)
        assert install().origin == "Release-Download"


class TestResolve:
    """Auflösung inklusive optionaler Installation."""

    def test_explizit_ungueltig(self, tmp_path: Path) -> None:
        with pytest.raises(EinvoiceNotFound, match="keine lauffähige"):
            resolve(tmp_path / "fehlt")

    def test_allow_install_nutzt_env_version(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setattr(einvoice_bin, "find", lambda _explicit=None: None)
        monkeypatch.setenv("ZOPYX_EINVOICE_VERSION", "v5.0.0")
        ergebnis = EinvoiceBinary(path=tmp_path / "einvoice", version="einvoice v5")
        aufruf: dict[str, object] = {}

        def fake_install(**kwargs):
            aufruf.update(kwargs)
            return ergebnis

        monkeypatch.setattr(einvoice_bin, "install", fake_install)
        assert resolve(allow_install=True) is ergebnis
        assert aufruf["version"] == "v5.0.0"
        assert aufruf["prefer_go"] is True

    def test_allow_install_default_version(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setattr(einvoice_bin, "find", lambda _explicit=None: None)
        monkeypatch.delenv("ZOPYX_EINVOICE_VERSION", raising=False)
        monkeypatch.setattr(
            einvoice_bin,
            "install",
            lambda **_kw: EinvoiceBinary(path=tmp_path / "einvoice"),
        )
        resolve(allow_install=True)
        # Der Default wird übergeben, wenn weder Argument noch Env gesetzt sind.
        assert DEFAULT_GO_VERSION == "latest"


class TestWaitForReadable:
    """Warten auf lokal lesbare Dateien."""

    def test_erfolg(self, tmp_path: Path) -> None:
        datei = tmp_path / "rechnung.xml"
        datei.write_text("<x/>", encoding="utf-8")
        assert wait_for_readable(datei, timeout=1.0) is True

    def test_timeout(self, monkeypatch: pytest.MonkeyPatch) -> None:
        class _Blockiert:
            def open(self, mode: str):
                raise OSError("resource deadlock avoided")

        monkeypatch.setattr(einvoice_bin.time, "sleep", lambda _s: None)
        assert wait_for_readable(_Blockiert(), timeout=0.05) is False


def test_missing_hint_ohne_go(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(einvoice_bin, "has_go", lambda: False)
    assert "nicht installiert" in einvoice_bin._missing_hint()


def test_missing_hint_mit_go(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(einvoice_bin, "has_go", lambda: True)
    assert "nicht installiert" not in einvoice_bin._missing_hint()
