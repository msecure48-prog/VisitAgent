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
    statuses = {row["step_key"]: row["status"] for row in steps}
    assert statuses == {
        "organization": "pending",
        "group": "pending",
        "review": "pending",
        "agreements": "pending",
        "commendations": "skipped",
        "discipline": "skipped",
        "report": "pending",
    }


def test_step_progress_survives_reopening_database(tmp_path):
    database = tmp_path / "visitagent.sqlite3"
    store = LocalStore(database)
    program_id = make_program(store)
    store.save_organization(program_id, "زمینی", 1, None)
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



def test_visit_program_keeps_review_step_enabled(tmp_path):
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
    assert steps["review"] == "pending"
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


def test_review_target_and_checklist_are_persisted(tmp_path):
    database = tmp_path / "visitagent.sqlite3"
    store = LocalStore(database)
    program_id = make_program(store)
    target_id = store.add_review_target(program_id, "PERSON-01", "1405/09/13")
    store.add_review_item(
        target_id, "متن بند بازبینه", 90, 3.8,
        own_rank="10", superior_rank="0", notes="توضیحات نمونه", item_order=1,
    )

    reopened = LocalStore(database)
    targets = reopened.list_review_targets(program_id)
    assert len(targets) == 1
    assert targets[0]["target_code"] == "PERSON-01"
    items = reopened.list_review_items(target_id)
    assert len(items) == 1
    assert items[0]["score"] == 90
    assert items[0]["execution_quality"] == 3.8
    assert items[0]["own_rank"] == "10"
    assert items[0]["superior_rank"] == "0"


def test_visit_program_can_have_review_target(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = store.create_program(
        "VISIT-002", visitor_unit="الف", visited_unit="ب",
        start_date="1405/09/12", end_date="1405/09/13",
        program_type="بازدید", inspection_type="بازدید عادی",
    )
    target_id = store.add_review_target(program_id, "PERSON-02", "1405/09/13")
    assert store.list_review_targets(program_id)[0]["id"] == target_id


def test_review_date_must_equal_program_end_date(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    try:
        store.add_review_target(program_id, "PERSON-03", "1405/09/12")
    except ValueError as exc:
        assert "program end date" in str(exc)
    else:
        raise AssertionError("Review date must match the program end date.")


def test_review_item_validates_score_and_quality(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    target_id = store.add_review_target(program_id, "PERSON-04", "1405/09/13")
    for score, quality in [(-1, 2), (101, 2), (50, -0.1), (50, 4.1)]:
        try:
            store.add_review_item(target_id, "بند", score, quality)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid review score or quality must be rejected.")


def test_agreements_default_to_no_follow_up_and_can_be_edited(tmp_path):
    database = tmp_path / "visitagent.sqlite3"
    store = LocalStore(database)
    program_id = make_program(store)
    agreement_id = store.add_agreement(program_id, "شرح توافق اول")
    first = store.list_agreements(program_id)
    assert len(first) == 1
    assert first[0]["description"] == "شرح توافق اول"
    assert first[0]["follow_up"] == 0

    store.update_agreement(agreement_id, "شرح اصلاح‌شده", True)
    updated = store.list_agreements(program_id)
    assert updated[0]["description"] == "شرح اصلاح‌شده"
    assert updated[0]["follow_up"] == 1

    reopened = LocalStore(database)
    assert reopened.list_agreements(program_id)[0]["follow_up"] == 1


def test_agreement_description_is_required_and_delete_works(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    for operation in (
        lambda: store.add_agreement(program_id, "   "),
        lambda: store.update_agreement(999, "متن", False),
    ):
        try:
            operation()
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid agreement operation must fail.")

    agreement_id = store.add_agreement(program_id, "توافق قابل حذف")
    assert store.delete_agreement(agreement_id) is True
    assert store.delete_agreement(agreement_id) is False
    assert store.list_agreements(program_id) == []


def test_bulk_agreement_import_is_saved_with_follow_up_disabled(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    count = store.add_agreements(
        program_id, ["شرح توافق اول", "شرح توافق دوم"]
    )
    rows = store.list_agreements(program_id)
    assert count == 2
    assert [row["description"] for row in rows] == [
        "شرح توافق اول", "شرح توافق دوم"
    ]
    assert [row["follow_up"] for row in rows] == [0, 0]


def test_bulk_agreement_import_rejects_empty_rows_without_partial_save(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    try:
        store.add_agreements(program_id, ["توافق معتبر", "   "])
    except ValueError:
        pass
    else:
        raise AssertionError("Bulk import with an empty description must fail.")
    assert store.list_agreements(program_id) == []


def test_commendation_and_discipline_use_fixed_articles_and_default_issuer(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    commendation_id = store.add_personnel_action(
        program_id, "commendation", "12345", "عملکرد شایسته"
    )
    discipline_id = store.add_personnel_action(
        program_id, "discipline", "67890", "عدم رعایت دستور"
    )

    commendation = store.list_personnel_actions(program_id, "commendation")[0]
    discipline = store.list_personnel_actions(program_id, "discipline")[0]
    assert commendation["id"] == commendation_id
    assert commendation["article_number"] == 113
    assert commendation["issuer"] == "فرمانده"
    assert commendation["reason"] == "عملکرد شایسته"
    assert discipline["id"] == discipline_id
    assert discipline["article_number"] == 116
    assert discipline["issuer"] == "فرمانده"


def test_personnel_action_edit_delete_and_validation(tmp_path):
    database = tmp_path / "visitagent.sqlite3"
    store = LocalStore(database)
    program_id = make_program(store)
    action_id = store.add_personnel_action(
        program_id, "commendation", "11111", "علت اولیه"
    )
    store.update_personnel_action(
        action_id, "22222", "علت اصلاح‌شده", "فرمانده"
    )
    reopened = LocalStore(database)
    row = reopened.list_personnel_actions(program_id, "commendation")[0]
    assert row["personnel_code"] == "22222"
    assert row["reason"] == "علت اصلاح‌شده"
    assert reopened.delete_personnel_action(action_id) is True
    assert reopened.delete_personnel_action(action_id) is False

    for args in [
        (program_id, "other", "33333", "علت"),
        (program_id, "commendation", " ", "علت"),
        (program_id, "discipline", "44444", " "),
    ]:
        try:
            reopened.add_personnel_action(*args)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid personnel action data must be rejected.")


def test_report_file_metadata_is_persisted_and_deduplicated(tmp_path):
    database = tmp_path / "visitagent.sqlite3"
    store = LocalStore(database)
    program_id = make_program(store)
    digest = "a" * 64
    first_id = store.add_source_file(
        program_id, "report.pdf", str(tmp_path / "Reports" / "report.pdf"),
        "report", digest,
    )
    duplicate_id = store.add_source_file(
        program_id, "copy.pdf", str(tmp_path / "Reports" / "copy.pdf"),
        "report", digest,
    )
    assert duplicate_id == first_id

    reopened = LocalStore(database)
    files = reopened.list_source_files(program_id, "report")
    assert len(files) == 1
    assert files[0]["original_name"] == "report.pdf"
    assert files[0]["sha256"] == digest
    assert reopened.delete_source_file(first_id) is True
    assert reopened.delete_source_file(first_id) is False
    assert reopened.list_source_files(program_id, "report") == []


def test_source_file_rejects_invalid_metadata_and_unknown_program(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    invalid = [
        (program_id, "", "path", "report", "a" * 64),
        (program_id, "file.pdf", "", "report", "a" * 64),
        (program_id, "file.pdf", "path", "report", "not-a-hash"),
        (999, "file.pdf", "path", "report", "a" * 64),
    ]
    for args in invalid:
        try:
            store.add_source_file(*args)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid source file metadata must fail.")

def test_report_search_combines_filters_and_calculates_completion(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    first = make_program(store)
    second = store.create_program(
        "TEST-002", visitor_unit="یگان ج", visited_unit="یگان د",
        start_date="1405/10/01", end_date="1405/10/02",
        program_type="بازدید", inspection_type="بازدید عادی",
    )
    store.update_step(first, "organization", "failed", "خطای نمونه")
    store.add_personnel(first, "12345", "group")
    store.add_personnel_action(first, "commendation", "23456", "علت")
    rows = store.search_program_reports({
        "program_code": "TEST-001",
        "visitor_unit": "بازدیدکننده",
        "date_from": "1405/09/01",
        "date_to": "1405/09/30",
        "group_personnel": "123",
        "commendation_personnel": "234",
        "completion_status": "خطادار",
    })
    assert len(rows) == 1
    assert rows[0]["id"] == first
    assert rows[0]["completion_status"] == "خطادار"
    assert rows[0]["group_personnel"] == "12345"
    assert rows[0]["commendation_personnel"] == "23456"
    assert store.search_program_reports({"completion_status": "تکمیل‌شده"}) == []


def test_report_search_validates_date_range(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    for filters in (
        {"date_from": "1405-09-01"},
        {"date_from": "1405/10/01", "date_to": "1405/09/01"},
    ):
        try:
            store.search_program_reports(filters)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid report date filters must be rejected.")


def test_excel_report_export_creates_rtl_workbook(tmp_path):
    from openpyxl import load_workbook
    from visitagent.reports import export_reports_to_excel

    store = LocalStore(tmp_path / "visitagent.sqlite3")
    make_program(store)
    rows = store.search_program_reports()
    destination = tmp_path / "reports" / "report.xlsx"
    export_reports_to_excel(rows, destination)
    workbook = load_workbook(destination)
    sheet = workbook["گزارش برنامه‌ها"]
    assert sheet.sheet_view.rightToLeft is True
    assert sheet.cell(1, 1).value == "کد برنامه"
    assert sheet.cell(2, 1).value == "TEST-001"


def test_report_html_is_rtl_and_contains_filtered_program_values(tmp_path):
    from visitagent.reports import build_report_html

    store = LocalStore(tmp_path / "visitagent.sqlite3")
    make_program(store)
    rows = store.search_program_reports()
    html = build_report_html(rows)
    assert "direction:rtl" in html
    assert "گزارش برنامه‌های بازدید و بازرسی" in html
    assert "TEST-001" in html

def test_program_step_preferences_defaults_and_persist(tmp_path):
    database = tmp_path / "visitagent.sqlite3"
    store = LocalStore(database)
    program_id = make_program(store)
    expected = {
        "organization": True, "group": True, "review": True,
        "agreements": True, "commendations": False,
        "discipline": False, "report": True,
    }
    assert store.get_step_preferences(program_id) == expected
    reopened = LocalStore(database)
    assert reopened.get_step_preferences(program_id) == expected


def test_program_step_preferences_skip_disabled_and_restore_enabled(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    preferences = store.get_step_preferences(program_id)
    preferences["agreements"] = False
    store.set_step_preferences(program_id, preferences)
    agreement_step = next(
        row for row in store.list_steps(program_id)
        if row["step_key"] == "agreements"
    )
    assert agreement_step["status"] == "skipped"
    assert agreement_step["details"] == "غیرفعال توسط کاربر"
    try:
        store.update_step(program_id, "agreements", "completed")
    except ValueError as exc:
        assert "disabled" in str(exc)
    else:
        raise AssertionError("Disabled sections must not be marked completed.")
    preferences["agreements"] = True
    store.set_step_preferences(program_id, preferences)
    agreement_step = next(
        row for row in store.list_steps(program_id)
        if row["step_key"] == "agreements"
    )
    assert agreement_step["status"] == "pending"


def test_visit_review_remains_enabled_by_default(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = store.create_program(
        "VISIT-PREF", visitor_unit="الف", visited_unit="ب",
        start_date="1405/09/12", end_date="1405/09/13",
        program_type="بازدید", inspection_type="بازدید عادی",
    )
    preferences = store.get_step_preferences(program_id)
    assert preferences["review"] is True
    review_step = next(row for row in store.list_steps(program_id) if row["step_key"] == "review")
    assert review_step["status"] == "pending"



def test_report_step_cannot_be_completed_before_verified_portal_upload(tmp_path):
    store = LocalStore(tmp_path / "visitagent.db")
    program_id = store.create_program(
        program_code="RPT-VERIFY",
        visitor_unit="یگان الف",
        visited_unit="یگان ب",
        start_date="1405/09/12",
        end_date="1405/09/13",
        program_type="بازدید",
        inspection_type="عادی",
    )
    try:
        store.update_step(program_id, "report", "completed", "فایل محلی انتخاب شد")
    except ValueError as exc:
        assert "uploaded to the intranet portal" in str(exc)
    else:
        raise AssertionError(
            "A locally stored report must not be marked completed before portal upload verification."
        )
    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    assert steps["report"]["status"] == "pending"


def test_group_step_cannot_be_completed_without_saved_members(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    try:
        store.update_step(program_id, "group", "completed")
    except ValueError as exc:
        assert "at least one saved group member" in str(exc)
    else:
        raise AssertionError("An empty group must not be marked completed.")

    store.add_personnel(program_id, "12345", "group")
    store.update_step(program_id, "group", "completed")
    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    assert steps["group"]["status"] == "completed"


def test_inspection_review_step_requires_five_saved_checklist_items(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    target_id = store.add_review_target(program_id, "REV-01", "1405/09/13")

    for index in range(4):
        store.add_review_item(
            target_id, f"بند {index + 1}", 90, 3.8, "۱۰", "۰", "", index + 1
        )
    try:
        store.update_step(program_id, "review", "completed")
    except ValueError as exc:
        assert "at least five checklist items" in str(exc)
    else:
        raise AssertionError("Four review items must not complete the inspection review.")

    store.add_review_item(
        target_id, "بند پنجم", 90, 3.8, "۱۰", "۰", "", 5
    )
    store.update_step(program_id, "review", "completed")
    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    assert steps["review"]["status"] == "completed"


def test_visit_review_can_be_skipped_without_review_data(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = store.create_program(
        "VISIT-REVIEW", visitor_unit="الف", visited_unit="ب",
        start_date="1405/09/12", end_date="1405/09/13",
        program_type="بازدید", inspection_type="بازدید عادی",
    )
    store.update_step(program_id, "review", "skipped", "برای بازدید لازم نیست")
    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    assert steps["review"]["status"] == "skipped"


def test_organization_step_cannot_be_completed_without_saved_details(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    try:
        store.update_step(program_id, "organization", "completed")
    except ValueError as exc:
        assert "saved organization details" in str(exc)
    else:
        raise AssertionError("Organization cannot complete without saved details.")

    store.save_organization(program_id, "زمینی", 1, None)
    store.update_step(program_id, "organization", "completed")
    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    assert steps["organization"]["status"] == "completed"


def test_visit_review_can_be_completed_with_five_checklist_items(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = store.create_program(
        "VISIT-REVIEW-COMPLETE", visitor_unit="الف", visited_unit="ب",
        start_date="1405/09/12", end_date="1405/09/13",
        program_type="بازدید", inspection_type="بازدید عادی",
    )
    target_id = store.add_review_target(program_id, "VISIT-REV", "1405/09/13")
    for index in range(5):
        store.add_review_item(target_id, f"بند {index + 1}", 90, 3.5, item_order=index + 1)
    store.update_step(program_id, "review", "completed")
    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    assert steps["review"]["status"] == "completed"


def test_review_item_can_be_updated_and_deleted(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    target_id = store.add_review_target(program_id, "RV-01", "1405/09/13")
    item_id = store.add_review_item(
        target_id, "متن اولیه", 70, 2.5, "رده الف", "رده ب", "توضیح اولیه", 1
    )

    store.update_review_item(
        item_id, "متن اصلاح‌شده", 95, 3.8, "رده جدید", "مافوق", "توضیح اصلاح‌شده"
    )
    row = store.list_review_items(target_id)[0]
    assert row["item_text"] == "متن اصلاح‌شده"
    assert row["score"] == 95
    assert row["execution_quality"] == 3.8
    assert row["own_rank"] == "رده جدید"
    assert row["superior_rank"] == "مافوق"
    assert row["notes"] == "توضیح اصلاح‌شده"

    store.delete_review_item(item_id)
    assert store.list_review_items(target_id) == []


def test_review_item_update_validates_values_and_unknown_id(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    target_id = store.add_review_target(program_id, "RV-02", "1405/09/13")
    item_id = store.add_review_item(target_id, "متن", 50, 2, item_order=1)

    for values in [
        ("", 50, 2),
        ("متن", 101, 2),
        ("متن", 50, 4.1),
    ]:
        try:
            store.update_review_item(item_id, *values)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid review item values must be rejected.")

    try:
        store.delete_review_item(999999)
    except ValueError:
        pass
    else:
        raise AssertionError("Deleting an unknown review item must fail.")


def test_clearing_stage_one_removes_only_stage_one_data(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    store.save_organization(program_id, "هوایی", 2, 120)
    store.add_personnel(program_id, "123456789", "group")
    store.add_personnel_action(program_id, "commendation", "123456789", "علت تشویق")
    store.add_agreement(program_id, "توافق اول")
    target_id = store.add_review_target(program_id, "بازبینه ۱", "1405/09/13")
    store.add_review_item(target_id, "بند اول", 80, 3.5)

    store.clear_workflow_stage_data(program_id, "stage_one")

    assert store.get_organization(program_id) is None
    assert store.list_personnel(program_id, "group") == []
    assert store.list_personnel_actions(program_id, "commendation") == []
    assert store.list_agreements(program_id) == []
    # Clearing the first tab must not erase the next tab's review data.
    assert len(store.list_review_targets(program_id)) == 1
    assert len(store.list_review_items(target_id)) == 1
    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    for key in ("organization", "group", "agreements", "commendations", "discipline"):
        assert steps[key]["status"] == "pending"
    assert steps["agreements"]["details"] == "__VISITAGENT_STAGE_CLEARED__"


def test_clearing_stage_two_removes_review_but_keeps_stage_one_data(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    store.save_organization(program_id, "زمینی", 1, 50)
    target_id = store.add_review_target(program_id, "بازبینه ۲", "1405/09/13")
    store.add_review_item(target_id, "بند دوم", 90, 4)

    store.clear_workflow_stage_data(program_id, "stage_two")

    assert store.list_review_targets(program_id) == []
    assert store.get_organization(program_id)["distance_km"] == 50
    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    assert steps["review"]["status"] == "pending"


def test_clearing_stage_three_does_not_remove_previous_stage_data(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    store.save_organization(program_id, "زمینی", 1, 50)
    store.add_agreement(program_id, "توافق محفوظ")

    store.clear_workflow_stage_data(program_id, "stage_three")

    assert store.get_organization(program_id)["distance_km"] == 50
    assert [row["description"] for row in store.list_agreements(program_id)] == ["توافق محفوظ"]



def test_replace_review_items_is_atomic_and_scoped_to_one_target(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    first_target = store.add_review_target(program_id, "RV-A", "1405/09/13")
    second_target = store.add_review_target(program_id, "RV-B", "1405/09/13")
    store.add_review_item(first_target, "بند محفوظ", 80, 3.5, item_order=1)
    store.add_review_item(second_target, "بند مستقل", 70, 2.5, item_order=1)

    try:
        store.replace_review_items(first_target, [
            {"item_text": "جایگزین معتبر", "score": 90, "execution_quality": 3.8},
            {"item_text": "", "score": 90, "execution_quality": 3.8},
        ])
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid replacement data must be rejected.")

    # Validation failure must not delete existing rows or touch another target.
    assert [row["item_text"] for row in store.list_review_items(first_target)] == ["بند محفوظ"]
    assert [row["item_text"] for row in store.list_review_items(second_target)] == ["بند مستقل"]

    count = store.replace_review_items(first_target, [
        {"item_text": "بند جدید اول", "score": 90, "execution_quality": 3.8},
        {"item_text": "بند جدید دوم", "score": 85, "execution_quality": 3.2},
    ])
    assert count == 2
    assert [row["item_text"] for row in store.list_review_items(first_target)] == [
        "بند جدید اول", "بند جدید دوم"
    ]
    assert [row["item_text"] for row in store.list_review_items(second_target)] == ["بند مستقل"]


def test_review_completion_requires_five_items_in_every_review_target(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    program_id = make_program(store)
    first_target = store.add_review_target(program_id, "RV-A", "1405/09/13")
    second_target = store.add_review_target(program_id, "RV-B", "1405/09/13")

    for index in range(5):
        store.add_review_item(first_target, f"بند اول {index + 1}", 90, 3.5, item_order=index + 1)
    for index in range(4):
        store.add_review_item(second_target, f"بند دوم {index + 1}", 90, 3.5, item_order=index + 1)

    try:
        store.update_step(program_id, "review", "completed")
    except ValueError as exc:
        assert "every saved review target" in str(exc)
    else:
        raise AssertionError("A review target with fewer than five items must block completion.")

    store.add_review_item(second_target, "بند دوم ۵", 90, 3.5, item_order=5)
    store.update_step(program_id, "review", "completed")
    steps = {row["step_key"]: row for row in store.list_steps(program_id)}
    assert steps["review"]["status"] == "completed"



def test_delete_program_removes_its_cascaded_workflow_data(tmp_path):
    store = LocalStore(tmp_path / "visitagent.sqlite3")
    first_id = make_program(store)
    second_id = store.create_program(
        "TEST-002",
        visitor_unit="یگان الف",
        visited_unit="یگان ب",
        start_date="1405/09/12",
        end_date="1405/09/13",
        program_type="بازدید",
    )
    store.add_personnel(first_id, "12345", "group")
    store.add_agreements(first_id, ["توافق آزمایشی"])
    target_id = store.add_review_target(first_id, "RV-01", "1405/09/13")
    store.add_review_item(target_id, "بند آزمایشی", 80, 3.5, item_order=1)

    assert store.delete_program(first_id) is True
    assert store.get_program(first_id) is None
    assert store.list_personnel(first_id, "group") == []
    assert store.list_agreements(first_id) == []
    assert store.list_review_targets(first_id) == []
    assert store.get_program(second_id) is not None
    assert store.delete_program(999999) is False
