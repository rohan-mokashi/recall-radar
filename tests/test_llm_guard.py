"""The quote check is what stops Claude from inventing a supplier. Test it
offline (no API call) against the real 23V-334 report text."""

from pathlib import Path

from recall_radar.llm_extract import quote_found

TEXT = (Path(__file__).parent / "fixtures" / "RCLRPT-23V334-3594.txt").read_text(encoding="utf-8")


def test_quote_guard():
    # Real sentence, with line breaks and curly quotes normalised away.
    assert quote_found("ruptures (allegations received: September 2, 2021 and February 18, 2022) of ARC-manufactured airbag inflators", TEXT)
    assert quote_found("expand Recalls 21V782 and 22V246 to all front-driver airbag modules containing an ARC “MC” variant inflator", TEXT)
    # Invented or altered quotes must fail.
    assert not quote_found("inflators made by Takata", TEXT)
    assert not quote_found("ARC-manufactured airbag inflators in 2016 model year", TEXT)
    assert not quote_found("   ", TEXT)


if __name__ == "__main__":
    test_quote_guard()
    print("ok")
