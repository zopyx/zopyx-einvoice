"""Asynchrone Ausführung von ``einvoice info`` und ``einvoice validate``."""

from __future__ import annotations

import asyncio
import contextlib
import json
import subprocess
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .einvoice_bin import wait_for_readable
from .models import FileResult, classify

#: Fehlermeldungen, die auf nicht-materialisierte iCloud-Dateien hindeuten.
_DATALESS_MARKERS = ("resource deadlock avoided", "deadlock avoided", "errno 11")
_MAX_ATTEMPTS = 3


@dataclass(slots=True)
class CommandOutput:
    returncode: int
    stdout: str
    stderr: str

    @property
    def text(self) -> str:
        return self.stdout.strip() or self.stderr.strip()


async def _run(argv: Sequence[str]) -> CommandOutput:
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out, err = await proc.communicate()
    return CommandOutput(
        returncode=proc.returncode or 0,
        stdout=out.decode("utf-8", "replace"),
        stderr=err.decode("utf-8", "replace"),
    )


def _parse_json(text: str) -> dict[str, Any] | None:
    text = text.strip()
    if not text:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # einvoice gibt gelegentlich Warnungen vor dem JSON aus
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return data if isinstance(data, dict) else None


def _materialize(path: Path) -> bool:
    """Fordert eine dataless iCloud-Datei über ``brctl`` an."""
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(
            ["brctl", "download", str(path)],
            capture_output=True,
            timeout=120,
            check=False,
        )
    return wait_for_readable(path, timeout=60.0)


async def _invoke(
    binary: str, args: Sequence[str], path: Path
) -> tuple[CommandOutput, dict | None]:
    last = CommandOutput(returncode=1, stdout="", stderr="")
    data: dict[str, Any] | None = None
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        last = await _run([binary, *args, str(path)])
        data = _parse_json(last.stdout)
        marker_source = (last.stdout + last.stderr).lower()
        dataless = any(m in marker_source for m in _DATALESS_MARKERS)
        if not dataless:
            return last, data
        if attempt == _MAX_ATTEMPTS:
            break
        await asyncio.to_thread(_materialize, path)
    return last, data


async def check_file(binary: str, path: Path) -> FileResult:
    """Prüft eine einzelne Datei und liefert das klassifizierte Ergebnis."""
    started = time.perf_counter()

    info_task = _invoke(binary, ("info", "--format", "json"), path)
    validate_task = _invoke(binary, ("validate", "--format", "json"), path)
    (info_out, info), (val_out, validation) = await asyncio.gather(info_task, validate_task)

    duration = time.perf_counter() - started
    if info is None and validation is None:
        fallback = (info_out.text or val_out.text or "keine Ausgabe von einvoice").strip()
        return FileResult(
            path=path,
            status=classify(path, info=None, validation=None).status,
            error=fallback,
            duration=duration,
        )

    result = classify(path, info=info, validation=validation, duration=duration)
    if result.error and "keine Ausgabe" in result.error:
        result.error = (info_out.text or val_out.text or result.error).strip()
    return result


async def check_files(
    binary: str,
    paths: Sequence[Path],
    *,
    jobs: int = 8,
    on_done: Callable[[FileResult], Awaitable[None] | None] | None = None,
) -> list[FileResult]:
    """Prüft mehrere Dateien parallel (begrenzt durch ``jobs``)."""
    semaphore = asyncio.Semaphore(max(1, jobs))
    results: list[FileResult] = []

    async def worker(p: Path) -> FileResult:
        async with semaphore:
            result = await check_file(binary, p)
        if on_done is not None:
            maybe = on_done(result)
            if asyncio.iscoroutine(maybe):
                await maybe
        return result

    tasks = [asyncio.create_task(worker(p)) for p in paths]
    for coro in asyncio.as_completed(tasks):
        results.append(await coro)
    order = {p: i for i, p in enumerate(paths)}
    results.sort(key=lambda r: order.get(r.path, 0))
    return results


def check_files_sync(
    binary: str,
    paths: Sequence[Path],
    *,
    jobs: int = 8,
    on_done: Callable[[FileResult], Awaitable[None] | None] | None = None,
) -> list[FileResult]:
    """Synchrone Hülle für :func:`check_files`."""
    return asyncio.run(check_files(binary, paths, jobs=jobs, on_done=on_done))
