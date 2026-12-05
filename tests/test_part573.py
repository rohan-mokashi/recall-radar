"""Parser test against a real Part 573 report (recall 23V-334, ARC inflators).

Fixture: tests/fixtures/RCLRPT-23V334-3594.txt, extracted with
`pdftotext -layout` from https://static.nhtsa.gov/odi/rcl/2023/RCLRPT-23V334-3594.PDF
"""

from pathlib import Path

from recall_radar.part573 import parse

FIXTURE = Path(__file__).parent / "fixtures" / "RCLRPT-23V334-3594.txt"


def test_supplier_and_chronology():
    r = parse(FIXTURE.read_text(encoding="utf-8"))
    assert r.recall_no == "23V-334"
    assert r.manufacturer == "General Motors, LLC"
    assert [s.name for s in r.suppliers] == ["ARC Automotive Inc."]
    assert r.suppliers[0].country == "United States"
    assert "Knoxville" in r.suppliers[0].address
    assert "September 2, 2021" in r.chronology
    assert "submitted pursuant" not in r.chronology


if __name__ == "__main__":
    test_supplier_and_chronology()
    print("ok")
