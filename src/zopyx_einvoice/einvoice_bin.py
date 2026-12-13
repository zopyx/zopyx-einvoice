"""Auffinden bzw. bei Bedarf Bauen der ``einvoice``-Binary.

Reihenfolge der Auflösung:

1. ``--einvoice PATH``
2. Umgebungsvariable ``ZOPYX_EINVOICE``
3. ``einvoice`` im ``PATH``
4. bekannte Installationsorte (``~/bin``, ``~/.local/bin``, ``/opt/homebrew/bin`` …)
5. bereits gebaute Binary im Cache-Verzeichnis
6. optionaler Build/Download (``go install`` bzw. Release-Tarball)
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

REPO = "speedata/einvoice"
GO_PACKAGE = "github.com/speedata/einvoice/cmd/einvoice"
ENV_BINARY = "ZOPYX_EINVOICE"
ENV_GO_VERSION = "ZOPYX_EINVOICE_VERSION"
DEFAULT_GO_VERSION = "latest"

_COMMON_LOCATIONS = (
    "~/bin/einvoice",
    "~/.local/bin/einvoice",
    "~/.go/bin/einvoice",
    "/opt/homebrew/bin/einvoice",
    "/usr/local/bin/einvoice",
)

#: Versionsausgabe muss wie ``einvoice v0.1.1`` (oder ``0.1.1``) aussehen.
_VERSION_RE = re.compile(r"\d+\.\d+")


class EinvoiceNotFound(RuntimeError):
    """Die einvoice-Binary wurde nicht gefunden und konnte nicht beschafft werden."""


@dataclass(slots=True)
class EinvoiceBinary:
    """Auflösungsergebnis inklusive Herkunft."""

    path: Path
    version: str = ""
    origin: str = "vorhanden"

    def __str__(self) -> str:  # pragma: no cover - Anzeige
        return f"{self.path} ({self.version})" if self.version else str(self.path)


def cache_dir() -> Path:
    """Plattformspezifisches Cache-Verzeichnis für heruntergeladene Binaries."""
    override = os.environ.get("ZOPYX_EINVOICE_CACHE")
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "zopyx-einvoice"
    xdg = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".cache"
    return base / "zopyx-einvoice"


def _is_executable(path: Path) -> bool:
    try:
        return path.is_file() and os.access(path, os.X_OK)
    except OSError:
        return False


def probe_version(path: Path, timeout: float = 15.0) -> str:
    """Ermittelt die Version der Binary; leerer String, wenn sie nicht läuft."""
    try:
        proc = subprocess.run(
            [str(path), "version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    out = (proc.stdout or "").strip() or (proc.stderr or "").strip()
    first = out.splitlines()[0].strip() if out else ""
    # Nur echte Versionsausgaben akzeptieren (kein Traceback einer kaputten Binary)
    if proc.returncode != 0 or not _VERSION_RE.search(first):
        return ""
    return first


def _candidates(explicit: str | os.PathLike[str] | None) -> list[tuple[Path, str]]:
    found: list[tuple[Path, str]] = []
    if explicit:
        found.append((Path(explicit).expanduser(), "--einvoice"))
    env_path = os.environ.get(ENV_BINARY)
    if env_path:
        found.append((Path(env_path).expanduser(), f"${ENV_BINARY}"))
    which = shutil.which("einvoice")
    if which:
        found.append((Path(which), "PATH"))
    for raw in _COMMON_LOCATIONS:
        found.append((Path(raw).expanduser(), "Standardpfad"))
    cached = cache_dir() / "bin" / "einvoice"
    found.append((cached, "Cache"))
    return found


def find(explicit: str | os.PathLike[str] | None = None) -> EinvoiceBinary | None:
    """Sucht eine lauffähige einvoice-Binary, ohne etwas zu installieren.

    Wird ein Pfad explizit vorgegeben, gilt ausschließlich dieser – es wird
    nicht stillschweigend auf eine andere Binary aus dem ``PATH`` ausgewichen.
    """
    for path, origin in _candidates(explicit):
        if _is_executable(path):
            version = probe_version(path)
            if version:
                return EinvoiceBinary(path=path.resolve(), version=version, origin=origin)
        if explicit and origin == "--einvoice":
            return None
    return None


def has_go() -> bool:
    return shutil.which("go") is not None


def install_via_go(
    *,
    version: str = DEFAULT_GO_VERSION,
    timeout: float = 600.0,
    log: list[str] | None = None,
) -> Path:
    """Baut einvoice mit ``go install`` in das Cache-Verzeichnis."""
    go = shutil.which("go")
    if not go:
        raise EinvoiceNotFound("go ist nicht installiert")
    target_bin = cache_dir() / "bin"
    target_bin.mkdir(parents=True, exist_ok=True)
    spec = f"{GO_PACKAGE}@{version}"
    env = dict(os.environ)
    env["GOBIN"] = str(target_bin)
    env.setdefault("CGO_ENABLED", "0")
    proc = subprocess.run(
        [go, "install", spec],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        check=False,
    )
    if log is not None:
        log.append(f"go install {spec}")
        if proc.stderr:
            log.append(proc.stderr.strip())
    binary = target_bin / "einvoice"
    if proc.returncode != 0 or not _is_executable(binary):
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise EinvoiceNotFound(
            "go install fehlgeschlagen: " + (detail[-1] if detail else f"Exit {proc.returncode}")
        )
    return binary


def _release_asset_name() -> str:
    machine = platform.machine().lower()
    arch = "arm64" if machine in {"arm64", "aarch64"} else "amd64"
    if sys.platform == "darwin":
        os_name = "macos"
    elif sys.platform.startswith("linux"):
        os_name = "linux"
    else:  # pragma: no cover - Windows-Support nur via Tarball nicht möglich
        raise EinvoiceNotFound(f"kein Release-Binary für {sys.platform}")
    return f"einvoice-{os_name}-{arch}.tar.gz"


def install_from_release(*, version: str = DEFAULT_GO_VERSION, timeout: float = 120.0) -> Path:
    """Lädt die vorgebaute Release-Binary herunter (Fallback ohne Go)."""
    asset = _release_asset_name()
    if version == DEFAULT_GO_VERSION:
        url = f"https://github.com/{REPO}/releases/latest/download/{asset}"
    else:
        tag = version if version.startswith("v") else f"v{version}"
        url = f"https://github.com/{REPO}/releases/download/{tag}/{asset}"

    target_dir = cache_dir() / "bin"
    target_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="zopyx-einvoice-") as tmp:
        archive = Path(tmp) / asset
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                archive.write_bytes(resp.read())
        except Exception as exc:
            raise EinvoiceNotFound(f"Download von {url} fehlgeschlagen: {exc}") from exc

        member = _extract_binary(archive, Path(tmp))
        binary = target_dir / "einvoice"
        shutil.copy2(member, binary)
        binary.chmod(binary.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return binary


def _extract_binary(archive: Path, dest: Path) -> Path:
    if archive.suffix == ".zip":  # pragma: no cover - Windows
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(dest)
    else:
        with tarfile.open(archive) as tf:
            tf.extractall(dest, filter="data")
    for candidate in dest.rglob("einvoice*"):
        if candidate.is_file() and candidate.suffix in {"", ".exe"}:
            return candidate
    raise EinvoiceNotFound(f"keine einvoice-Binary im Archiv {archive.name}")


def install(
    *,
    prefer_go: bool = True,
    version: str = DEFAULT_GO_VERSION,
    log: list[str] | None = None,
) -> EinvoiceBinary:
    """Beschafft einvoice: bevorzugt ``go install``, sonst Release-Download."""
    errors: list[str] = []
    if prefer_go and has_go():
        try:
            path = install_via_go(version=version, log=log)
            return EinvoiceBinary(path=path, version=probe_version(path), origin="go install")
        except (EinvoiceNotFound, subprocess.SubprocessError) as exc:
            errors.append(f"go install: {exc}")
    try:
        path = install_from_release(version=version)
        return EinvoiceBinary(path=path, version=probe_version(path), origin="Release-Download")
    except EinvoiceNotFound as exc:
        errors.append(f"Download: {exc}")
    raise EinvoiceNotFound("; ".join(errors) or "einvoice konnte nicht beschafft werden")


def resolve(
    explicit: str | os.PathLike[str] | None = None,
    *,
    allow_install: bool = False,
    prefer_go: bool = True,
    version: str | None = None,
    log: list[str] | None = None,
) -> EinvoiceBinary:
    """Liefert eine nutzbare Binary oder wirft :class:`EinvoiceNotFound`."""
    binary = find(explicit)
    if binary is not None:
        return binary
    if explicit:
        raise EinvoiceNotFound(f"{explicit} ist keine lauffähige einvoice-Binary")
    if not allow_install:
        raise EinvoiceNotFound(_missing_hint())
    wanted = version or os.environ.get(ENV_GO_VERSION) or DEFAULT_GO_VERSION
    return install(prefer_go=prefer_go, version=wanted, log=log)


def _missing_hint() -> str:
    hint = [
        "einvoice wurde nicht gefunden.",
        f"Installation: go install {GO_PACKAGE}@latest  (oder {REPO}-Release herunterladen)",
        "Alternativ: zopyx-einvoice --install-einvoice …  bzw. Pfad via --einvoice setzen.",
    ]
    if not has_go():
        hint.append("Hinweis: 'go' ist auf diesem System nicht installiert.")
    return "\n".join(hint)


def wait_for_readable(path: Path, timeout: float = 30.0) -> bool:
    """Wartet, bis eine (evtl. iCloud-dataless) Datei lokal lesbar ist."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with path.open("rb") as fh:
                fh.read(1)
        except OSError:
            time.sleep(1.0)
            continue
        return True
    return False
