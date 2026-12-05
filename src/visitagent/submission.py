"""Deterministic final-submission policy for VisitAgent.

The first two operations are prerequisites: if either fails, later portal
sections are not attempted. Failures in the remaining seven sections are
reported independently and do not stop subsequent sections.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping


@dataclass(frozen=True)
class SubmissionStepResult:
    key: str
    title: str
    status: str
    detail: str


@dataclass(frozen=True)
class SubmissionRunResult:
    results: tuple[SubmissionStepResult, ...]
    success: bool
    stopped_at: str | None


STEPS: tuple[tuple[str, str, bool], ...] = (
    ("prediction", "پیش‌بینی برنامه", True),
    ("execution", "اجرای برنامه", True),
    ("organization", "سازماندهی", False),
    ("group", "گروه", False),
    ("review", "بازبینه", False),
    ("agreements", "توافقات", False),
    ("commendations", "تشویقات", False),
    ("discipline", "تنبیهات", False),
    ("report", "گزارش", False),
)


def _invoke(handler: Callable[[], object]) -> tuple[bool, str]:
    try:
        outcome = handler()
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"

    if isinstance(outcome, SubmissionStepResult):
        return outcome.status == "success", outcome.detail
    if outcome is False:
        return False, "سامانه ثبت این بخش را تأیید نکرد."
    if isinstance(outcome, str):
        return True, outcome.strip() or "ثبت توسط سامانه تأیید شد."
    return True, "ثبت توسط سامانه تأیید شد."


def run_submission(
    handlers: Mapping[str, Callable[[], object]],
    enabled_sections: Mapping[str, bool] | None = None,
) -> SubmissionRunResult:
    """Run the nine portal operations in order and retain every outcome.

    The first two operations are mandatory prerequisites. A failure in either
    stops the run. Failures in optional sections are recorded and execution
    continues with the next section.
    """
    enabled = enabled_sections or {}
    results: list[SubmissionStepResult] = []
    stopped_at: str | None = None

    for key, title, prerequisite in STEPS:
        if not prerequisite and not enabled.get(key, True):
            results.append(
                SubmissionStepResult(
                    key, title, "skipped", "این بخش طبق تنظیمات برنامه غیرفعال است."
                )
            )
            continue

        handler = handlers.get(key)
        if handler is None:
            ok, detail = False, "اتصال ثبت این بخش به سامانه هنوز پیاده‌سازی نشده است."
        else:
            ok, detail = _invoke(handler)

        status = "success" if ok else "error"
        results.append(SubmissionStepResult(key, title, status, detail))

        if not ok and prerequisite:
            stopped_at = key
            break

    all_steps_accounted_for = len(results) == len(STEPS)
    success = (
        stopped_at is None
        and all_steps_accounted_for
        and all(item.status in {"success", "skipped"} for item in results)
    )
    return SubmissionRunResult(tuple(results), success, stopped_at)
