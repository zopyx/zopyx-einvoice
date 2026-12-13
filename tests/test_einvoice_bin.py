"""Tests für das Auffinden/Beschaffen der einvoice-Binary."""

from __future__ import annotations

from pathlib import Path

import pytest

from zopyx_einvoice import einvoice_bin
from zopyx_einvoice.einvoice_bin import EinvoiceNotFound, cache_dir, find, resolve


def test_cache_dir_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", str(tmp_path / "cache"))
    assert cache_dir() == tmp_path / "cache"


def test_find_explicit_binary(fake_einvoice: Path) -> None:
    found = find(fake_einvoice)
    assert found is not None
    assert found.path == fake_einvoice.resolve()
    assert found.version.startswith("einvoice")


def test_find_explicit_non_binary(tmp_path: Path) -> None:
    bogus = tmp_path / "keine-binary"
    bogus.write_text("nur text")
    bogus.chmod(0o644)
    assert find(bogus) is None


def test_resolve_uses_env_var(monkeypatch: pytest.MonkeyPatch, fake_einvoice: Path) -> None:
    monkeypatch.setenv("ZOPYX_EINVOICE", str(fake_einvoice))
    monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: None)
    monkeypatch.setattr(einvoice_bin, "_COMMON_LOCATIONS", ())
    resolved = resolve()
    assert resolved.path == fake_einvoice.resolve()
    assert resolved.origin == "$ZOPYX_EINVOICE"


def test_resolve_missing_without_install(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ZOPYX_EINVOICE", raising=False)
    monkeypatch.setattr(einvoice_bin.shutil, "which", lambda _name: None)
    monkeypatch.setattr(einvoice_bin, "_COMMON_LOCATIONS", ())
    monkeypatch.setenv("ZOPYX_EINVOICE_CACHE", "/nonexistent-cache")
    with pytest.raises(EinvoiceNotFound, match="einvoice wurde nicht gefunden"):
        resolve(allow_install=False)


def test_missing_hint_mentions_install_command() -> None:
    hint = einvoice_bin._missing_hint()
    assert "go install" in hint


def test_install_from_release_urls() -> None:
    assert einvoice_bin._release_asset_name().startswith("einvoice-")
    assert einvoice_bin._release_asset_name().endswith(".tar.gz")
