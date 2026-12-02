"""Create a clearly marked local demo program for UI and workflow testing."""

from __future__ import annotations

import hashlib
from pathlib import Path

from visitagent.storage import LocalStore, WORKFLOW_STEPS


DEMO_PROGRAM_CODE = "DEMO-1405-001"


def create_demo_program(store: LocalStore) -> int:
    """Create one synthetic inspection record with data in every workflow section.

    The record is stored in the normal local database but is visibly marked DEMO.
    It never contacts the office portal and contains no real personnel information.
    Repeated calls return the existing demo record instead of duplicating it.
    """
    existing = next(
        (
            row for row in store.list_programs()
            if row["program_code"] == DEMO_PROGRAM_CODE
        ),
        None,
    )
    if existing is not None:
        return int(existing["id"])

    preferences = {key: True for key, _ in WORKFLOW_STEPS}
    program_id = store.create_program(
        DEMO_PROGRAM_CODE,
        step_preferences=preferences,
        visitor_unit="یگان نمونه بازدیدکننده",
        visited_unit="یگان نمونه بازدیدشونده",
        start_date="1405/09/10",
        end_date="1405/09/11",
        program_type="بازرسی",
        inspection_type="بازرسی آزمایشی",
    )

    store.save_organization(program_id, "زمینی", 1, 25)
    store.add_personnel(program_id, "DEMO-10001", "group")
    store.add_personnel(program_id, "DEMO-10002", "group")

    target_id = store.add_review_target(
        program_id, "DEMO-REVIEW-01", "1405/09/11"
    )
    for index in range(1, 6):
        store.add_review_item(
            target_id,
            f"بند آزمایشی بازبینی شماره {index}",
            90 - index,
            3.5,
            own_rank="نمونه",
            superior_rank="نمونه",
            notes=f"توضیحات آزمایشی بند {index}",
            item_order=index,
        )

    store.add_agreement(
        program_id,
        "نمونه توافق: پیگیری و تکمیل مستندات تا موعد مقرر.",
        follow_up=True,
        item_order=1,
    )
    store.add_personnel_action(
        program_id, "commendation", "DEMO-10001", "عملکرد نمونه برای آزمایش"
    )
    store.add_personnel_action(
        program_id, "discipline", "DEMO-10002", "مورد آزمایشی برای بررسی فرم"
    )

    report_dir = store.database_path.parent / "Programs" / str(program_id) / "Reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / "DEMO-report.txt"
    report_bytes = (
        "VisitAgent demonstration report\n"
        "This is synthetic test content only.\n"
    ).encode("utf-8")
    report_path.write_bytes(report_bytes)
    digest = hashlib.sha256(report_bytes).hexdigest()
    store.add_source_file(
        program_id, report_path.name, str(report_path), "report", digest
    )

    for key, _ in WORKFLOW_STEPS:
        if key == "report":
            store.update_step(
                program_id,
                key,
                "in_progress",
                "فایل نمونه فقط در رایانه ذخیره شده است؛ بارگذاری در سامانه اداره انجام نشده و این مرحله فقط شبیه‌سازی می‌شود.",
            )
        else:
            store.update_step(
                program_id,
                key,
                "completed",
                "اطلاعات ساختگی حالت آزمایشی؛ هیچ داده‌ای به سامانه اداره ارسال نشده است.",
            )
    return program_id
