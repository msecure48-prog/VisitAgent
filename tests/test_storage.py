from visitagent.storage import LocalStore, WORKFLOW_STEPS


def make_program(store):
    return store.create_program(
        "TEST-001",
        visitor_unit="یگان بازدیدکننده",
        visited_unit="یگان بازدیدشونده",
        start_date="1405/09/12",
        end_date="1405/09/13",
        program_type="بازرسی",
        inspection_type="بازرسی عمومی",
    )


def test_database_initializes_and_creates_program(tmp_path):
    store = LocalStore(tmp_path / "data" / "visitagent.sqlite3")
    program_id = make_program(store)
    assert program_id > 0
    rows = store.list_programs()
    assert len(rows) == 1
    assert rows[0]["program_code"] == "TEST-001"
    assert rows[0]["visitor_unit"] == "یگان بازدیدکننده"
    assert rows[0]["program_type"] == "بازرسی"
    assert rows[0]["inspection_type"] == "بازرسی عمومی"


def test_program_code_cannot_be_empty(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    try:
        store.create_program("   ")
    except ValueError as exc:
        assert "program_code" in str(exc)
    else:
        raise AssertionError("An empty program code should be rejected.")


def test_new_program_gets_seven_pending_steps(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    steps = store.list_steps(program_id)
    assert [row["step_key"] for row in steps] == [key for key, _ in WORKFLOW_STEPS]
    assert {row["status"] for row in steps} == {"pending"}


def test_step_progress_survives_reopening_database(tmp_path):
    database = tmp_path / "visitagent.sqlite3"
    store = LocalStore(database)
    program_id = make_program(store)
    store.update_step(program_id, "organization", "completed", "اطلاعات ذخیره شد")
    store.update_step(program_id, "group", "in_progress", "در حال ثبت اعضا")

    reopened = LocalStore(database)
    steps = {row["step_key"]: row for row in reopened.list_steps(program_id)}
    assert steps["organization"]["status"] == "completed"
    assert steps["organization"]["details"] == "اطلاعات ذخیره شد"
    assert steps["group"]["status"] == "in_progress"


def test_personnel_is_not_added_twice_for_same_role(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    assert store.add_personnel(program_id, "12345", "group") is True
    assert store.add_personnel(program_id, " 12345 ", "group") is False
    assert store.list_personnel(program_id, "group") == ["12345"]
    # The same person may have a separate role in the same program.
    assert store.add_personnel(program_id, "12345", "commendation") is True


def test_invalid_step_status_is_rejected(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    try:
        store.update_step(program_id, "organization", "finished")
    except ValueError as exc:
        assert "Invalid step status" in str(exc)
    else:
        raise AssertionError("An unknown step status should be rejected.")



def test_visit_program_skips_review_step(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = store.create_program(
        "VISIT-001",
        visitor_unit="یگان الف",
        visited_unit="یگان ب",
        start_date="1405/09/12",
        end_date="1405/09/12",
        program_type="بازدید",
        inspection_type="بازدید عادی",
    )
    steps = {row["step_key"]: row["status"] for row in store.list_steps(program_id)}
    assert steps["review"] == "skipped"
    assert steps["group"] == "pending"


def test_organization_details_are_saved_and_updated(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)

    store.save_organization(program_id)
    first = store.get_organization(program_id)
    assert first["travel_mode"] == "زمینی"
    assert first["supervision_days"] == 1
    assert first["distance_km"] is None

    store.save_organization(program_id, "هوایی", 2.5, 120)
    updated = store.get_organization(program_id)
    assert updated["travel_mode"] == "هوایی"
    assert updated["supervision_days"] == 2.5
    assert updated["distance_km"] == 120


def test_organization_rejects_invalid_values(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    for args in [
        (program_id, "دریایی", 1, None),
        (program_id, "زمینی", 0, None),
        (program_id, "زمینی", 1, -1),
    ]:
        try:
            store.save_organization(*args)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid organization values must be rejected.")


def test_personnel_can_be_edited_and_deleted(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    assert store.add_personnel(program_id, "11111", "group") is True
    store.update_personnel(program_id, "11111", "22222", "group")
    assert store.list_personnel(program_id, "group") == ["22222"]
    assert store.delete_personnel(program_id, "22222", "group") is True
    assert store.list_personnel(program_id, "group") == []
    assert store.delete_personnel(program_id, "22222", "group") is False


def test_personnel_edit_rejects_duplicate_code(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    store.add_personnel(program_id, "11111", "group")
    store.add_personnel(program_id, "22222", "group")
    try:
        store.update_personnel(program_id, "11111", "22222", "group")
    except ValueError as exc:
        assert "already registered" in str(exc)
    else:
        raise AssertionError("Editing to an existing personnel code must fail.")
