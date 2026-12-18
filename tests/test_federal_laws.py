"""Public and Private Laws, Statutes at Large, and Federal Register cites.

URL forms were checked against govinfo's link service on 2026-12-18: the
Public Law link service answers from the 104th Congress, the Statutes at
Large from volume 1, the Federal Register from volume 1 (PDF).
"""

from jetcite import lookup, scan_text
from jetcite.legacy import legacy_cite_type, search_hint, to_legacy_dict
from jetcite.models import CitationType
from jetcite.patterns.federal_laws import FederalLawMatcher

GOV = "https://www.govinfo.gov/link"


def _one(text):
    results = FederalLawMatcher().find_all(text)
    assert len(results) == 1, results
    return results[0]


# ── Public and Private Laws ──────────────────────────────────────


def test_public_law_bluebook_form():
    c = _one("Pub. L. No. 111-148")
    assert c.normalized == "Pub. L. No. 111-148"
    assert c.cite_type == CitationType.SESSION_LAW
    assert c.jurisdiction == "us"
    assert [s.url for s in c.sources] == [
        f"{GOV}/plaw/111/public/148?link-type=html",
        f"{GOV}/plaw/111/public/148?link-type=pdf",
    ]


def test_public_law_variant_forms():
    for text in ("Pub. L. 111-148", "Pub.L. No. 111-148", "Pub.L.No.111-148",
                 "Public Law 111-148", "P.L. 111-148", "Pub. L. No. 111–148",
                 "Public Law 111—148"):
        assert _one(text).normalized == "Pub. L. No. 111-148", text


def test_private_law():
    c = _one("Priv. L. No. 104-1")
    assert c.normalized == "Priv. L. No. 104-1"
    assert c.sources[0].url == f"{GOV}/plaw/104/private/1?link-type=html"


def test_public_law_section_pinpoint():
    c = FederalLawMatcher().find_all(
        "Pub. L. No. 96-611, § 8(a)(c)(2)(B), 94 Stat. 3566")[0]
    assert c.pinpoint == "§ 8(a)(c)(2)(B)"
    assert c.components["section"] == "8(a)(c)(2)(B)"


def test_public_law_before_104th_congress_has_no_url():
    # govinfo's Public Law collection starts with the 104th Congress (1995).
    c = _one("Public Law 94-142")
    assert c.normalized == "Pub. L. No. 94-142"
    assert c.sources == []
    assert _one("Pub. L. No. 104-5").sources


def test_pennsylvania_pl_page_is_not_a_public_law():
    # Pennsylvania cites its session laws "P.L. 905": no hyphenated number.
    assert FederalLawMatcher().find_all("Act of May 1, 1929, P.L. 905") == []


# ── Statutes at Large ────────────────────────────────────────────


def test_statutes_at_large():
    c = _one("124 Stat. 119")
    assert c.normalized == "124 Stat. 119"
    assert c.cite_type == CitationType.SESSION_LAW
    assert c.pinpoint is None
    assert c.sources[0].url == f"{GOV}/statute/124/119?link-type=pdf"


def test_statutes_at_large_pinpoint():
    c = _one("124 Stat. 119, 242 (2010)")
    assert c.pinpoint == "at 242"
    # The URL addresses the cited first page, the authority itself.
    assert c.sources[0].url.endswith("/statute/124/119?link-type=pdf")


def test_statutes_at_large_next_cite_is_not_a_pin():
    c = _one("124 Stat. 119, 42 U.S.C. § 18001")
    assert c.pinpoint is None


def test_statutes_at_large_without_space():
    assert _one("98 Stat.1976").normalized == "98 Stat. 1976"


def test_statutes_at_large_old_volume():
    c = _one("act of July 13, 1866, c. 176 (14 Stat. 92)")
    assert c.sources[0].url == f"{GOV}/statute/14/92?link-type=pdf"


def test_lettered_volume_recognized_without_url():
    c = _one("68A Stat. 134")
    assert c.normalized == "68A Stat. 134"
    assert c.sources == []


def test_state_statutes_are_not_statutes_at_large():
    m = FederalLawMatcher()
    assert m.find_all("Minn. Stat. § 609.02") == []
    assert m.find_all("Wis. Stat. § 1.01 (2020)") == []


# ── Federal Register ─────────────────────────────────────────────


def test_federal_register_with_pin():
    c = _one("81 Fed. Reg. 31,376, 31,380 (May 23, 2016)")
    assert c.normalized == "81 Fed. Reg. 31,376"
    assert c.cite_type == CitationType.REGULATION
    assert c.pinpoint == "at 31,380"
    assert c.sources[0].url == f"{GOV}/fr/81/31376?link-type=pdf"


def test_federal_register_four_digit_page_has_no_comma():
    # Bluebook rule 6.2(a): commas only in numbers of five or more digits.
    assert _one("81 Fed. Reg. 1234").normalized == "81 Fed. Reg. 1234"
    assert _one("44 Fed. Reg. 67584, 67593 (1979)").pinpoint == "at 67,593"


def test_federal_register_variant_forms():
    for text in ("81 FR 31376", "81 Fed.Reg. 31,376", "81 F.R. 31376"):
        assert _one(text).normalized == "81 Fed. Reg. 31,376", text


def test_fed_rules_decisions_is_not_the_register():
    assert FederalLawMatcher().find_all("100 F.R.D. 200 (D.N.D. 1983)") == []
    assert FederalLawMatcher().find_all("Fed. R. Civ. P. 56") == []


# ── Through the scanner and the legacy dict ─────────────────────


def test_scan_text_typical_sentence():
    text = ("The Act, Pub. L. No. 111-148, 124 Stat. 119 (2010) (codified at "
            "42 U.S.C. § 18001), and the rule, 81 Fed. Reg. 31,376, "
            "31,380 (May 23, 2016).")
    got = [c.normalized for c in scan_text(text)]
    assert got == ["Pub. L. No. 111-148", "124 Stat. 119",
                   "42 U.S.C. § 18001", "81 Fed. Reg. 31,376"]


def test_lookup():
    assert lookup("123 Stat. 5").sources[0].name == "govinfo"


def test_legacy_types_and_hints():
    fr = lookup("81 Fed. Reg. 31,376")
    assert legacy_cite_type(fr) == "regulation"
    assert search_hint(fr) == "81 FR 31376"
    stat = lookup("124 Stat. 119")
    assert legacy_cite_type(stat) == "session_law"
    assert to_legacy_dict(stat)["url"] == f"{GOV}/statute/124/119?link-type=pdf"


# ── Short forms and Id. page pins ────────────────────────────────


def _pins(text):
    return [(c.raw_text, c.pin_page, c.parent_normalized)
            for c in scan_text(text, include_pin_cites=True,
                               include_occurrences=True) if c.is_pin_cite]


def test_id_page_pin_reaches_the_federal_register():
    got = _pins("81 Fed. Reg. 31,376, 31,380 (May 23, 2016). Id. at 31,402.")
    assert got == [("Id. at 31,402", "31,402", "81 Fed. Reg. 31,376")]


def test_federal_register_short_form():
    got = _pins("81 Fed. Reg. 31,376 (May 23, 2016). See 81 Fed. Reg. at 31,390.")
    assert got == [("81 Fed. Reg. at 31,390", "31,390", "81 Fed. Reg. 31,376")]


def test_statutes_at_large_short_form_and_chained_id():
    got = _pins("124 Stat. 119, 242 (2010). See 124 Stat. at 250; id. at 260.")
    assert got == [("124 Stat. at 250", "250", "124 Stat. 119"),
                   ("id. at 260", "260", "124 Stat. 119")]


def test_bare_id_inherits_a_statutes_at_large_page():
    pin = [c for c in scan_text("124 Stat. 119, 242 (2010). Id.",
                                include_pin_cites=True,
                                include_occurrences=True) if c.is_pin_cite][0]
    assert pin.pin_page == "242" and pin.pinpoint == "at 242"


def test_page_pin_still_skips_a_code_section():
    # A U.S.C. section takes subdivision pins, never pages: "id. at 367"
    # after one reaches back to the case.
    got = _pins("Smith v. Jones, 512 F.3d 363, 365 (8th Cir. 2008); "
                "42 U.S.C. § 1983. Id. at 367.")
    assert got == [("Id. at 367", "367", "512 F.3d 363")]


def test_spaced_comma_is_not_a_thousands_separator():
    got = _pins("512 F.3d 363 (8th Cir. 2008). Id. at 12, 15.")
    assert got == [("Id. at 12", "12", "512 F.3d 363")]
