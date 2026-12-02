from pathlib import Path

from visitagent.demo_data import DEMO_PROGRAM_CODE, create_demo_program
from visitagent.storage import LocalStore, WORKFLOW_STEPS


def test_demo_program_populates_every_section_without_portal_upload(tmp_path):
    store = LocalStore(tmp_path / "Data" / "visitagent.sqlite3")

    program_id = create_demo_program(store)

    program = store.get_program(program_id)
    assert program["program_code"] == DEMO_PROGRAM_CODE
    assert program["program_type"] == "بازرسی"
    assert store.get_organization(program_id)["travel_mode"] == "زمینی"
    assert len(store.list_personnel(program_id, "group")) == 2

    targets = store.list_review_targets(program_id)
    assert len(targets) == 1
    assert len(store.list_review_items(targets[0]["id"])) == 5
    assert len(store.list_agreements(program_id)) == 1
    assert len(store.list_personnel_actions(program_id, "commendation")) == 1
    assert len(store.list_personnel_actions(program_id, "discipline")) == 1

    report_files = store.list_source_files(program_id, "report")
    assert len(report_files) == 1
    assert Path(report_files[0]["stored_path"]).is_file()

    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    for key, _ in WORKFLOW_STEPS:
        if key == "report":
            assert steps[key]["status"] == "in_progress"
            assert "ارسال نشده" not in steps[key]["details"]
            assert "سامانه اداره" in steps[key]["details"]
        else:
            assert steps[key]["status"] == "completed"


def test_demo_program_creation_is_idempotent(tmp_path):
    store = LocalStore(tmp_path / "Data" / "visitagent.sqlite3")

    first_id = create_demo_program(store)
    second_id = create_demo_program(store)

    assert first_id == second_id
    demo_rows = [
        row for row in store.list_programs()
        if row["program_code"] == DEMO_PROGRAM_CODE
    ]
    assert len(demo_rows) == 1
