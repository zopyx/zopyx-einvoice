"""zopyx-einvoice - ZUGFeRD/Factur-X/XRechnung Konformitätsprüfung für Rechnungen."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("zopyx-einvoice")
except PackageNotFoundError:  # pragma: no cover - editable/source checkout
    __version__ = "0.1.0"

__all__ = ["__version__"]
