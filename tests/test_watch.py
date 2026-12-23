"""The daily agent's decision rules, tested offline (no NHTSA or Telegram calls)."""

from recall_radar import names, notify
from recall_radar.watch import areas, find_exposure, memo_html, same_part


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


def test_misspelt_supplier():
    assert names.supplier_key("UMOVIO Germany GmbH") == names.supplier_key("AUMOVIO Components Malaysia Sdn. Bhd.")


def test_in_house():
    assert names.is_in_house("Ford Motor Company", "Ford Motor Company")
    assert names.is_in_house("General Motors LLC - Spring Hill", "General Motors, LLC")
    assert names.is_in_house("Altec Industries", "Altec Industries, Inc.")
    assert names.is_in_house("Daimler Truck North America", "Daimler Trucks North America LLC")
    assert names.is_in_house("Winnebago Motorhomes", "Winnebago Industries, Inc.")
    assert names.is_in_house("Winnebago of Indiana", "Winnebago Towable")
    assert names.is_in_house("E-ONE, Inc.", "E-One Incorporated")
    assert names.is_in_house("PACCAR", "PACCAR Incorporated")
    assert not names.is_in_house("Winnebago Industries", "Ford Motor Company")
    assert not names.is_in_house("Toyota Boshoku Indiana", "Toyota Motor Engineering & Manufacturing")
    assert not names.is_in_house("Mack Molding", "Jayco, Inc.")
    assert not names.is_in_house("Hyundai Mobis", "Hyundai Motor America")        # a supplier, not Hyundai
    assert not names.is_in_house("Mitsubishi Electric", "Mitsubishi Motors North America")
    assert not names.is_in_house("Robert Bosch LLC", "Ford Motor Company")


def test_areas():
    assert areas("SERVICE BRAKES, HYDRAULIC:ANTILOCK|AIR BAGS:FRONTAL") == {"SERVICE BRAKES, HYDRAULIC", "AIR BAGS"}
    assert areas("UNKNOWN OR OTHER|EQUIPMENT:OTHER:LABELS") == set()


def test_exposure():
    history = [
        row("24V100000", "GM", "Robert Bosch LLC", "SERVICE BRAKES, HYDRAULIC:POWER ASSIST:VACUUM", "2024-03-01"),
        row("24V150000", "Nissan", "Bosch", "SERVICE BRAKES, HYDRAULIC:ANTILOCK:CONTROL UNIT", "2024-05-01"),
        row("25V200000", "Toyota", "Bosch Corporation", "ELECTRICAL SYSTEM:SOFTWARE", "2025-06-01"),
        row("25V300000", "Ford", "Robert Bosch LLC", "SERVICE BRAKES, HYDRAULIC", "2025-07-01"),  # same carmaker
        row("25V400000", "Honda", "Denso", "SERVICE BRAKES, HYDRAULIC", "2025-08-01"),           # other supplier
    ]
    new = row("26V793000", "Ford", "Bosch North America", "SERVICE BRAKES, HYDRAULIC:POWER ASSIST:HYDRAULIC")
    e = find_exposure(new, history)
    assert [h["campno"] for h in e.strong] == ["24V100000"]          # GM: same sub-system (power assist)
    assert [h["campno"] for h in e.area] == ["24V150000"]            # Nissan: brakes, but the ABS unit
    assert [h["campno"] for h in e.weak] == ["25V200000"]            # Toyota: another area altogether
    # A part the carmaker made itself is never an exposure.
    assert find_exposure(row("26V794000", "Ford", "Ford Motor Company", "ENGINE", in_house="yes"), history) is None


def test_same_part():
    def r(components, parts=""):
        return row("26V001000", "Ford", "Bosch", components, parts=parts)
    # Same sub-system.
    assert same_part(r("STEERING:GEAR BOX:SHAFT PITMAN"), r("STEERING:GEAR BOX"))
    # Same area, different sub-system, no shared part word: not the same part.
    assert not same_part(r("STEERING:LINKAGES:TIE ROD", "Tie Rod"), r("STEERING:GEAR BOX", "Steering gear"))
    # Different sub-system, but the part names share a distinctive word.
    assert same_part(r("BACK OVER PREVENTION:DISPLAY FUNCTION", "Central Vision Park Assist Module"),
                     r("BACK OVER PREVENTION:SOFTWARE", "Central Vision Park Assist Module"))
    # The area's own words ('brake') and general words ('module') do not count.
    assert not same_part(r("SERVICE BRAKES, HYDRAULIC:ANTILOCK", "Brake control module"),
                         r("SERVICE BRAKES, HYDRAULIC:POWER ASSIST", "Brake booster module"))
    # Only the area given (GM/Ford ARC inflators, 23V-334): cannot tell parts apart, so it counts.
    assert same_part(r("AIR BAGS", "Driver Front Airbag Module"), r("AIR BAGS:FRONTAL:PASSENGER"))
    # Different areas never match.
    assert not same_part(r("STEERING:GEAR BOX"), r("AIR BAGS"))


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


def test_daily_run_sends_big_recalls_and_keeps_small_ones_for_monday():
    from datetime import date
    from recall_radar import watch
    history = [row("24V100000", "GM", "Robert Bosch LLC", "STEERING:GEAR BOX", "2024-03-01")]
    state = watch.State(rows=list(history), processed={}, alerts={})
    big = row("26V900000", "Ford", "Bosch", "STEERING:GEAR BOX", "2026-12-07")
    small = row("26V901000", "Jayco", "Bosch", "STEERING:GEAR BOX", "2026-12-07")
    big["units"], small["units"] = "50000", "400"
    camps = {r["campno"]: watch.Campaign(r["campno"], "V", r["carmaker"], "20261207", "20261207")
             for r in (big, small)}
    found = {big["campno"]: big, small["campno"]: small}
    saved = (watch.State.load, watch.State.save, watch.download_bulk, watch.load_campaigns, watch.read_supplier)
    try:
        watch.State.load = classmethod(lambda cls: state)
        watch.State.save = lambda self: None
        watch.download_bulk = lambda *a, **k: None
        watch.load_campaigns = lambda z: camps
        watch.read_supplier = lambda c: ("supplier", [found[c.campno]], "", "RCLRPT-X.pdf")
        sent = []
        today = date(2026, 12, 8)                      # a Tuesday: no digest
        watch.run_daily(today, sent.append, log=lambda *a: None)
    finally:
        (watch.State.load, watch.State.save, watch.download_bulk, watch.load_campaigns, watch.read_supplier) = saved
    assert len(sent) == 1 and "26V-900" in sent[0]      # only the big recall is alerted
    kinds = {a["campno"]: a["kind"] for a in state.alerts.values()}
    assert kinds == {"26V900000": "exposure", "26V901000": "small_exposure"}
    digest = watch.digest_html(state, date(2026, 12, 8), date(2026, 12, 14))
    assert "Smaller supplier matches" in digest and "26V-901" in digest


def test_recheck_finds_missed_suppliers_and_alerts_only_for_recent_ones():
    from datetime import date
    from recall_radar import watch
    history = row("24V100000", "GM", "Robert Bosch LLC", "STEERING:GEAR BOX", "2024-03-01")
    late = row("26V900000", "Ford", "Bosch", "STEERING:GEAR BOX", "2026-12-07")     # read by the daily run
    old = row("25V500000", "Jayco", "Bosch", "STEERING:GEAR BOX", "2025-06-01")     # read by the backfill
    late["units"] = old["units"] = "50000"

    def done(campno, d, resolved, status="no_supplier"):
        return {"campno": campno, "report_date": d, "status": status, "resolved": resolved, "attempts": "1",
                "note": "blank", "report_file": "RCLRPT-OLD.pdf"}
    state = watch.State(rows=[history], alerts={}, processed={
        "26V900000": done("26V900000", "2026-12-07", "2026-12-20"),
        "25V500000": done("25V500000", "2025-06-01", "backfill"),
        "25V600000": done("25V600000", "2025-07-01", "backfill"),      # still blank
        "25V700000": done("25V700000", "2025-08-01", "backfill"),      # download fails
        "24V100000": done("24V100000", "2024-03-01", "backfill", "supplier")})
    camps = {c: watch.Campaign(c, "V", "X", p["report_date"].replace("-", ""), "") for c, p in state.processed.items()}
    found = {"26V900000": late, "25V500000": old}
    asked = []

    def read(c):
        asked.append(c.campno)
        if c.campno == "25V700000":
            raise OSError("network")
        r = found.get(c.campno)
        return ("supplier", [r], "", "RCLRPT-X.pdf") if r else ("no_supplier", [], "blank", "RCLRPT-X.pdf")
    saved = (watch.State.load, watch.State.save, watch.download_bulk, watch.load_campaigns, watch.read_supplier)
    try:
        watch.State.load = classmethod(lambda cls: state)
        watch.State.save = lambda self: None
        watch.download_bulk = lambda *a, **k: None
        watch.load_campaigns = lambda z: camps
        watch.read_supplier = read
        sent = []
        counts = watch.run_recheck(2023, 2026, date(2026, 12, 23), sent.append, log=lambda *a: None)
        again = watch.run_recheck(2023, 2026, date(2026, 12, 23), sent.append, log=lambda *a: None)
    finally:
        (watch.State.load, watch.State.save, watch.download_bulk, watch.load_campaigns, watch.read_supplier) = saved
    assert "24V100000" not in asked                                      # already named: left alone
    assert counts["supplier"] == 2 and counts["no_supplier"] == 1 and counts["errors"] == 1
    assert len(sent) == 1 and "26V-900" in sent[0]                       # the old find is history, not news
    assert state.processed["25V500000"]["status"] == "supplier"
    assert state.processed["25V500000"]["resolved"] == "backfill"        # stays out of the weekly digest
    assert state.processed["25V700000"]["status"] == "no_supplier"       # an error changes nothing
    assert len(state.rows) == 3 and "supplier" not in again               # nothing added twice


def test_feed():
    from datetime import date
    from recall_radar import watch
    from recall_radar.feed import build_feed
    old = row("25V100000", "GM", "Robert Bosch LLC", "STEERING:GEAR BOX", "2025-03-01", parts="Steering gear")
    big = row("26V900000", "Ford", "Bosch", "STEERING:GEAR BOX", "2026-11-01", parts="Gear assembly")
    small = row("26V901000", "Jayco", "Bosch", "STEERING:GEAR BOX", "2026-11-02")
    small["units"], big["units"] = "400", "50000"
    own = row("26V902000", "Ford", "Ford Motor Company", "ENGINE:BLOCK", "2026-11-03", in_house="yes")
    state = watch.State(rows=[old, big, small, own], processed={}, alerts={})
    f = build_feed(state, date(2026, 12, 7))
    assert [m["id"] for m in f["matches"]] == ["26V-901", "26V-900"]          # newest first
    assert [m["alerted"] for m in f["matches"]] == [False, True]              # 1,000-vehicle threshold
    first = f["matches"][1]["earlier"][0]
    assert first["id"] == "25V-100" and first["reportFile"] and first["nhtsaUrl"].endswith("25V100")
    assert f["latest"][0]["id"] == "26V-902" and f["latest"][0]["inHouse"] is True


if __name__ == "__main__":
    test_names()
    test_misspelt_supplier()
    test_in_house()
    test_areas()
    test_exposure()
    test_same_part()
    test_memo_cites_sources()
    test_clean_token()
    test_feed()
    test_recheck_finds_missed_suppliers_and_alerts_only_for_recent_ones()
    test_daily_run_sends_big_recalls_and_keeps_small_ones_for_monday()
    print("ok")
