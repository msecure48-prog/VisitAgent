from visitagent.storage import LocalStore


def test_database_initializes_and_creates_program(tmp_path):
    store = LocalStore(tmp_path / "data" / "visitagent.sqlite3")
    program_id = store.create_program(
        "TEST-001",
        visitor_unit="یگان بازدیدکننده",
        visited_unit="یگان بازدیدشونده",
        start_date="1405/09/12",
        end_date="1405/09/13",
        program_type="بازرسی",
        inspection_type="بازرسی عمومی",
    )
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
