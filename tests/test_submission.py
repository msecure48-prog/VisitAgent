from visitagent.submission import run_submission


def successful_handlers(calls):
    return {
        key: (lambda step=key: calls.append(step) or f"{step} ثبت شد")
        for key in (
            "prediction", "execution", "organization", "group", "review",
            "agreements", "commendations", "discipline", "report",
        )
    }


def test_all_nine_operations_run_in_the_required_order():
    calls = []
    result = run_submission(successful_handlers(calls))

    assert calls == [
        "prediction", "execution", "organization", "group", "review",
        "agreements", "commendations", "discipline", "report",
    ]
    assert result.success is True
    assert result.stopped_at is None
    assert all(item.status == "success" for item in result.results)


def test_prediction_failure_stops_every_later_operation():
    calls = []
    handlers = successful_handlers(calls)
    handlers["prediction"] = lambda: False

    result = run_submission(handlers)

    assert calls == []
    assert len(result.results) == 1
    assert result.results[0].key == "prediction"
    assert result.results[0].status == "error"
    assert result.stopped_at == "prediction"
    assert result.success is False


def test_execution_failure_stops_the_seven_following_sections():
    calls = []
    handlers = successful_handlers(calls)
    handlers["execution"] = lambda: False

    result = run_submission(handlers)

    assert calls == ["prediction"]
    assert [item.key for item in result.results] == ["prediction", "execution"]
    assert result.results[-1].status == "error"
    assert result.stopped_at == "execution"


def test_failure_in_optional_section_is_reported_but_does_not_stop_later_steps():
    calls = []
    handlers = successful_handlers(calls)
    handlers["review"] = lambda: False

    result = run_submission(handlers)

    assert calls == [
        "prediction", "execution", "organization", "group",
        "agreements", "commendations", "discipline", "report",
    ]
    review = next(item for item in result.results if item.key == "review")
    assert review.status == "error"
    assert result.results[-1].key == "report"
    assert result.results[-1].status == "success"
    assert result.success is False
    assert result.stopped_at is None


def test_disabled_optional_section_is_skipped_without_calling_handler():
    calls = []
    result = run_submission(
        successful_handlers(calls),
        enabled_sections={"agreements": False},
    )

    agreement = next(item for item in result.results if item.key == "agreements")
    assert agreement.status == "skipped"
    assert "agreements" not in calls
    assert result.success is True


def test_handler_exception_is_captured_as_failure():
    def fail():
        raise RuntimeError("portal unavailable")

    handlers = successful_handlers([])
    handlers["prediction"] = fail
    result = run_submission(handlers)

    assert result.results[0].status == "error"
    assert "portal unavailable" in result.results[0].detail
    assert result.stopped_at == "prediction"
