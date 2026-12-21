"""State appellate reporters, Illinois public-domain cites, and cases cited only
to Westlaw or Lexis."""

import pytest

from jetcite.legacy import to_legacy_dict
from jetcite.scanner import scan_text


def _scan(text):
    return scan_text(text, resolve=False, include_pin_cites=True, include_occurrences=True)


def _by(text):
    return {c.normalized: c for c in _scan(text)}


@pytest.mark.parametrize("printed, normalized", [
    ("999 Ill. App. 3d 501", "999 Ill. App. 3d 501"),
    ("999 Ill.App.3d 501", "999 Ill. App. 3d 501"),
    ("999 Cal.App.4th 501", "999 Cal. App. 4th 501"),
    ("99 Wn. App. 2d 501", "99 Wash. App. 2d 501"),
    ("999 Wn.2d 501", "999 Wash. 2d 501"),
    ("999 Wash.App. 501", "999 Wash. App. 501"),
    ("999 Md.App. 501", "999 Md. App. 501"),
    ("999 N.J. Super. 501", "999 N.J. Super. 501"),
    ("999 Pa.Super. 501", "999 Pa. Super. 501"),
    ("999 Mass. App. Ct. 501", "999 Mass. App. Ct. 501"),
    ("999 Mass.App.Ct. 501", "999 Mass. App. Ct. 501"),
    ("999 Mass. App.Ct. 501", "999 Mass. App. Ct. 501"),
    ("999 Wis. 2d 501", "999 Wis. 2d 501"),
    ("999 Minn. 501", "999 Minn. 501"),
])
def test_state_reporters(printed, normalized):
    assert normalized in _by(f"Doe v. Roe, {printed} (2001).")


def test_official_reporter_keeps_its_pin_and_its_parallel():
    c = _by("In re Doe, 999 Ill. App. 3d 501, 508, 999 N.E.2d 9015 (2001).")
    lead = c["999 Ill. App. 3d 501"]
    assert lead.pinpoint == "at 508"
    assert lead.parallel_cites == ["999 N.E.2d 9015"]
    assert c["999 N.E.2d 9015"].antecedent_name == "In re Doe"


@pytest.mark.parametrize("full, short", [
    ("999 Ill. App. 3d 501", "999 Ill. App. 3d at 509"),
    ("999 Neb. 501", "999 Neb. at 505"),
    ("999 Mass. App. Ct. 501", "999 Mass.App.Ct. at 505"),
    ("99 Wn. App. 2d 501", "99 Wn. App. 2d at 509"),
    ("999 Cal. Rptr. 3d 501", "999 Cal.Rptr.3d at 505"),
])
def test_state_reporter_short_forms(full, short):
    pin = next(c for c in _scan(f"In re Doe, {full} (2001). See {short}.") if c.is_pin_cite)
    parent = next(c for c in _scan(f"In re Doe, {full} (2001).") if not c.is_pin_cite)
    assert pin.parent_normalized == parent.normalized


def test_illinois_court_is_part_of_the_cite():
    c = _by("In re Doe, 2021 IL App (1st) 999001, ¶ 6, 999 N.E.3d 9914; "
            "People v. Doe, 2021 IL 999002.")
    assert c["2021 IL App (1st) 999001"].pinpoint == "¶ 6"
    assert c["2021 IL App (1st) 999001"].parallel_cites == ["999 N.E.3d 9914"]
    assert c["2021 IL 999002"].pinpoint is None


def test_public_domain_pin_lists():
    c = _by("Smith v. Doe, 2010 UT 999, ¶¶ 7, 12, 999 P.3d 9001.")["2010 UT 999"]
    assert c.pinpoint == "¶ 7"
    assert [p.value for p in c.pins] == ["7", "12"]
    assert c.parallel_cites == ["999 P.3d 9001"]


def test_westlaw_cite():
    cites = _scan("In re Doe, No. 01-23-45678-CV, 2022 WL 9999999, at *6 "
                  "(Tex. App. Jan. 2, 2022). Id. at *7.")
    full, short = cites
    assert full.normalized == "2022 WL 9999999"
    assert full.pinpoint == "at *6"
    assert full.antecedent_name == "In re Doe"
    assert short.parent_normalized == "2022 WL 9999999" and short.pin_page == "*7"
    d = to_legacy_dict(full)
    assert d["cite_type"] == "unreported_case" and d["url"] is None


@pytest.mark.parametrize("cite", [
    "2022 Tex. App. LEXIS 99999", "2019 U.S. Dist. LEXIS 12345", "2020 N.D. LEXIS 88"])
def test_lexis_cite(cite):
    assert cite in _by(f"Doe v. Roe, {cite}.")


@pytest.mark.parametrize("printed, normalized", [
    ("2022 Minn.App. LEXIS 99999", "2022 Minn. App. LEXIS 99999"),
    ("2022 Tenn.App.LEXIS 99999", "2022 Tenn. App. LEXIS 99999"),
    ("2022 U.S.Dist. LEXIS 99999", "2022 U.S. Dist. LEXIS 99999"),
    ("2022 N.D. LEXIS 99999", "2022 N.D. LEXIS 99999"),
])
def test_one_spelling_for_one_database(printed, normalized):
    assert normalized in _by(f"Doe v. Roe, {printed}.")


@pytest.mark.parametrize("text, name", [
    ("Orange Hose Company, No. 1 v. Roe, 9 N.D. 9001", "Roe"),
    ("Orange Lodge, No. 77, A. B. C. v. Roe, 9 N. D. 9001", "A. B. C. v. Roe"),
    ("Order of Oranges, No. 778 vs. Roe, 9 N.D. 9001", "Roe"),
    ("Doe v. Roe, No. 01-23-45678-CV, 2022 WL 9999999", "Doe v. Roe"),
    ("Doe v. Roe, Nos. 22-1 & 22-2, 2022 WL 9999999", "Doe v. Roe"),
])
def test_docket_number_is_not_a_partys_number(text, name):
    """"Company, No. 1 v. Roe" lost its name to the docket-number rule."""
    got = _scan(text)[0].antecedent_name
    assert got and got.endswith(name)


@pytest.mark.parametrize("prose", [
    "In 2022 WL Corporation sold 40 units.", "The 5 Minn. counties agreed.",
    "He ran a search on LEXIS 12 times in 2020."])
def test_prose_is_not_a_cite(prose):
    assert _scan(prose) == []
