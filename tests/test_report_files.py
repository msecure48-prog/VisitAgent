from visitagent.report_files import copy_report_file, sha256_file


def test_report_file_copy_preserves_exact_original_bytes(tmp_path):
    source = tmp_path / "source report.pptx"
    destination = tmp_path / "program" / "Reports" / "report.pptx"
    original = bytes(range(256)) * 37 + b"\x00VisitAgent\xff"
    source.write_bytes(original)

    digest = sha256_file(source)
    assert copy_report_file(source, destination, expected_sha256=digest) == digest
    assert destination.read_bytes() == original
    assert source.read_bytes() == original
    assert sha256_file(destination) == digest


def test_existing_report_copy_is_reused_only_when_hash_matches(tmp_path):
    source = tmp_path / "source.pdf"
    destination = tmp_path / "stored.pdf"
    source.write_bytes(b"original opaque bytes")
    destination.write_bytes(b"original opaque bytes")

    digest = copy_report_file(source, destination)
    assert sha256_file(destination) == digest

    destination.write_bytes(b"different bytes")
    try:
        copy_report_file(source, destination, expected_sha256=digest)
    except ValueError as exc:
        assert "content hash differs" in str(exc)
    else:
        raise AssertionError("A mismatched existing report file must not be silently reused.")
