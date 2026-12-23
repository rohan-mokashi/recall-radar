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


def fixture(name: str) -> str:
    from pathlib import Path
    return (Path(__file__).parent / "fixtures" / name).read_text(encoding="utf-8")


def test_blank_block_before_the_named_supplier():
    # Real report (BMW, 106,405 vehicles): an empty supplier block, then Visteon
    # in a second block that does not repeat the "Component Manufacturer" heading.
    s = parse(fixture("RCLRPT-26V821-3705.txt")).suppliers
    assert [(x.name, x.country) for x in s] == [("Visteon Corporation", "Germany")]


def test_two_suppliers_in_one_section():
    text = """
Component Manufacturer

Tier of Supplier: Tier 1
Supplier Type:    OEM
Name:             Alpha Seats
Address:          1 Main Street
Country:          Mexico

Tier of Supplier: Tier 2
Name:             Beta Springs
Country:          Canada

Tier of Supplier:
Name:             Alpha Seats
Country:

Involved Components

Component Name 1: Seat
Name:             Not a supplier
"""
    assert [(x.name, x.tier, x.country) for x in parse(text).suppliers] == [
        ("Alpha Seats", "Tier 1", "Mexico"), ("Beta Springs", "Tier 2", "Canada")]


def test_page_header_inside_the_section():
    # The page header can be laid out in more than one way, depending on the
    # version of pdftotext; none of them may hide the supplier (26V-564).
    for header in ("Part 573 Safety Recall Report          Page 3 of 5\n\n      26V564\n",
                   "Part 573 Safety Recall Report     26V564     Page 3 of 5\n",
                   "Part 573 Safety Recall Report\n      26V564\n     Page 3 of 5\n"):
        text = ("\nComponent Manufacturer\n\nTier of Supplier:\n\n"
                "  The information contained in this report was submitted pursuant to 49 CFR § 573\n\f"
                + header + "\nSupplier Type:  OEM\nName:           LIGHT BOY\nCountry:        Japan\n\nInvolved Components\n")
        assert [x.name for x in parse(text).suppliers] == ["LIGHT BOY"], header


def test_recall_number_printed_on_a_form_line():
    # pdftotext can put the page header's recall number at the end of any line
    # of the form (26V-128: on the heading itself).
    lines = ["Component Manufacturer", "Tier of Supplier: Tier 1", "Supplier Type:", "Name: Gamma Brakes", "Country: Japan"]
    for i in range(len(lines)):
        text = "\n".join(ln + " " * 40 + "26V128" if j == i else ln for j, ln in enumerate(lines)) + "\nInvolved Components\n"
        assert [(x.name, x.tier, x.country) for x in parse(text).suppliers] == [("Gamma Brakes", "Tier 1", "Japan")], text
    blank = "Component Manufacturer\nTier of Supplier:\nName:" + " " * 40 + "26V128\nInvolved Components\n"
    assert parse(blank).suppliers == []


def test_unread_supplier_text():
    from recall_radar.part573 import unread_supplier_text
    assert unread_supplier_text(LAYOUT_2025_BLANK_NAME) == ""
    odd = "Component Manufacturer\n\nTier of Supplier:\nName\n   Gamma Brakes\nInvolved Components\n"
    assert "Gamma Brakes" in unread_supplier_text(odd)


if __name__ == "__main__":
    test_2025_layout()
    test_inline_layout()
    test_supplier_section_across_page_break()
    test_blank_block_before_the_named_supplier()
    test_two_suppliers_in_one_section()
    test_page_header_inside_the_section()
    test_recall_number_printed_on_a_form_line()
    test_unread_supplier_text()
    print("ok")
