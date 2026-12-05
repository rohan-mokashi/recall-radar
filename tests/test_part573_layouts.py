"""The three Part 573 layouts seen in NHTSA filings (snippets copied from real
reports: 26V307 Hyundai, 26V765 Honda, 14V763 Subaru)."""

from recall_radar.part573 import parse

LAYOUT_2025 = """
Component Manufacturer
     Tier of Supplier: Tier 2
        Supplier Type: OEM
               Name: ARC Automotive, Inc.
      Component Name 1: INFLATOR ASS'Y-ADV
"""

LAYOUT_2025_BLANK_TIER = """
Component Manufacturer
     Tier of Supplier:
        Supplier Type:
               Name: Takata (no longer exists)
"""

LAYOUT_2025_BLANK_NAME = """
Component Manufacturer
     Tier of Supplier:
        Supplier Type:
               Name:
      Component Name 1: CAB
"""

LAYOUT_INLINE = """
Component: Front passenger airbag inflator • Component Manufacturer: TK Holdings,
Inc. • Address: 888 16th Street NW – Suite 800 Washington, DC 20006 • Phone
• Component Manufacturer: Takata Corporation
• Identification of Component: Front passenger airbag inflator
"""


def test_2025_layout():
    s = parse(LAYOUT_2025).suppliers
    assert [(x.name, x.tier) for x in s] == [("ARC Automotive, Inc.", "Tier 2")]
    assert [x.name for x in parse(LAYOUT_2025_BLANK_TIER).suppliers] == ["Takata (no longer exists)"]
    assert parse(LAYOUT_2025_BLANK_NAME).suppliers == []


def test_inline_layout():
    assert [x.name for x in parse(LAYOUT_INLINE).suppliers] == ["TK Holdings, Inc.", "Takata Corporation"]


def test_supplier_section_across_page_break():
    # Real report: the page footer falls between "Component Manufacturer" and "Name:".
    from pathlib import Path
    text = (Path(__file__).parent / "fixtures" / "RCLRPT-26V020-2665.txt").read_text(encoding="utf-8")
    assert [(x.name, x.tier) for x in parse(text).suppliers] == [("Lippert", "Tier 1")]


if __name__ == "__main__":
    test_2025_layout()
    test_inline_layout()
    test_supplier_section_across_page_break()
    print("ok")
