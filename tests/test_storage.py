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
    )
    assert program_id > 0
    with store.connect() as connection:
        row = connection.execute(
            "SELECT program_code, visitor_unit, program_type FROM programs WHERE id = ?",
            (program_id,),
        ).fetchone()
    assert row["program_code"] == "TEST-001"
    assert row["visitor_unit"] == "یگان بازدیدکننده"
    assert row["program_type"] == "بازرسی"
