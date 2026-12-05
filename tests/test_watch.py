"""The daily agent's decision rules, tested offline (no NHTSA or Telegram calls)."""

from recall_radar import names, notify
from recall_radar.watch import areas, find_exposure, memo_html


def row(campno, carmaker, supplier, components, date="2026-11-20", in_house="", parts="", report="RCLRPT-X.pdf"):
    return {
        "campno": campno, "recall_id": f"{campno[:3]}-{campno[3:6]}", "report_date": date,
        "carmaker": carmaker, "filer": carmaker, "models": "2024 Example Car", "components": components,
        "parts": parts, "units": "1200", "supplier": names.supplier(supplier),
        "supplier_key": names.supplier_key(supplier), "supplier_as_written": supplier, "country": "",
        "tier": "", "in_house": in_house, "report_file": report,
        "report_url": f"https://static.nhtsa.gov/odi/rcl/2026/{report}", "source": "Part 573 report",
    }


def test_names():
    # Variants of one supplier group together; distinct companies do not.
    assert names.supplier_key("Robert Bosch LLC") == names.supplier_key("Bosch Automotive Service Solutions")
    assert names.supplier_key("Continental Automotive Systems, Inc.") == names.supplier_key("Continental Teves")
    assert names.supplier_key("Continental Structural Plastics") != names.supplier_key("Continental Teves")
    assert names.supplier_key("Acme Brakes of America, Inc.") == names.supplier_key("ACME BRAKES USA LLC")
    assert names.supplier_key("Mitsubishi Electric Automotive America") != names.supplier_key("Mitsubishi Motors")
    # Airbag rules from the backtest still win.
    assert names.supplier("TK Holdings Inc.") == "Takata"


def test_in_house():
    assert names.is_in_house("Ford Motor Company", "Ford Motor Company")
    assert names.is_in_house("General Motors LLC - Spring Hill", "General Motors, LLC")
    assert names.is_in_house("Altec Industries", "Altec Industries, Inc.")
    assert names.is_in_house("Daimler Truck North America", "Daimler Trucks North America LLC")
    assert not names.is_in_house("Hyundai Mobis", "Hyundai Motor America")        # a supplier, not Hyundai
    assert not names.is_in_house("Mitsubishi Electric", "Mitsubishi Motors North America")
    assert not names.is_in_house("Robert Bosch LLC", "Ford Motor Company")


def test_areas():
    assert areas("SERVICE BRAKES, HYDRAULIC:ANTILOCK|AIR BAGS:FRONTAL") == {"SERVICE BRAKES, HYDRAULIC", "AIR BAGS"}
    assert areas("UNKNOWN OR OTHER|EQUIPMENT:OTHER:LABELS") == set()


def test_exposure():
    history = [
        row("24V100000", "GM", "Robert Bosch LLC", "SERVICE BRAKES, HYDRAULIC:ANTILOCK", "2024-03-01"),
        row("25V200000", "Toyota", "Bosch Corporation", "ELECTRICAL SYSTEM:SOFTWARE", "2025-06-01"),
        row("25V300000", "Ford", "Robert Bosch LLC", "SERVICE BRAKES, HYDRAULIC", "2025-07-01"),  # same carmaker
        row("25V400000", "Honda", "Denso", "SERVICE BRAKES, HYDRAULIC", "2025-08-01"),           # other supplier
    ]
    new = row("26V793000", "Ford", "Bosch North America", "SERVICE BRAKES, HYDRAULIC:FOUNDATION COMPONENTS")
    e = find_exposure(new, history)
    assert [h["campno"] for h in e.strong] == ["24V100000"]          # GM, same supplier, same part area
    assert [h["campno"] for h in e.weak] == ["25V200000"]            # Toyota, same supplier, other part
    # A part the carmaker made itself is never an exposure.
    assert find_exposure(row("26V794000", "Ford", "Ford Motor Company", "ENGINE", in_house="yes"), history) is None


def test_memo_cites_sources():
    history = [row("24V100000", "GM", "Robert Bosch LLC", "SERVICE BRAKES, HYDRAULIC", "2024-03-01",
                   parts="ABS modulator", report="RCLRPT-24V100-1111.PDF")]
    new = row("26V793000", "Ford", "Bosch North America <Ltd>", "SERVICE BRAKES, HYDRAULIC",
              parts="Brake booster", report="RCLRPT-26V793-2222.PDF")
    text = memo_html(find_exposure(new, history))
    # Each recall number and report file appears, linked to NHTSA.
    for needle in ("26V-793", "RCLRPT-26V793-2222.PDF", "24V-100", "RCLRPT-24V100-1111.PDF",
                   "https://www.nhtsa.gov/recalls?nhtsaId=26V793", "https://www.nhtsa.gov/recalls?nhtsaId=24V100"):
        assert needle in text, needle
    assert "not proof of the same defect" in text
    assert "&lt;Ltd&gt;" in text and "<Ltd>" not in text                 # names are escaped for Telegram


def test_clean_token():
    fake = "123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    for raw in (fake, f" {fake}\n", f'"{fake}"', f"bot{fake}", fake[:20] + "\n" + fake[20:]):
        assert notify.clean_token(raw) == fake, raw
    assert notify.TOKEN_SHAPE.match(fake)
    assert not notify.TOKEN_SHAPE.match("123456789")


if __name__ == "__main__":
    test_names()
    test_in_house()
    test_areas()
    test_exposure()
    test_memo_cites_sources()
    test_clean_token()
    print("ok")
