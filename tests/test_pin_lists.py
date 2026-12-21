"""Lists of pinpoints under one citation: "¶¶ 7, 12"; "477, 480"."""

import pytest

from jetcite.cleanup import preprocess_document_text
from jetcite.legacy import to_legacy_dict
from jetcite.scanner import scan_text


def _scan(text):
    return scan_text(text, resolve=False, include_pin_cites=True,
                     include_occurrences=True)


def _values(text, starts):
    c = next(c for c in _scan(text) if c.raw_text.startswith(starts))
    return [p.value for p in c.pins]


C = "Interest of Doe, 2001 ND 937, ¶ 5, 999 N.W.2d 9001. "
K = "Koller v. State, 512 N.W.2d 470 (N.D. 1994). "


@pytest.mark.parametrize("text, starts, values", [
    (C + "Id. ¶¶ 7, 12.", "Id.", ["7", "12"]),
    (C + "Id. at ¶¶ 7, 12.", "Id.", ["7", "12"]),
    (C + "*Id.* ¶¶ 7, 12.", "*Id.*", ["7", "12"]),
    (C + "Id. ¶¶ 7 and 12.", "Id.", ["7", "12"]),
    (C + "Id. ¶¶ 7, 9, and 12.", "Id.", ["7", "9", "12"]),
    (C + "Id. ¶¶ 7 & 12.", "Id.", ["7", "12"]),
    (C + "Id. ¶¶ 7-9, 12–14, 16.", "Id.", ["7-9", "12–14", "16"]),
    (C + "Id. ¶ 7, ¶ 12.", "Id.", ["7", "12"]),
    (C + "Id. ¶¶ 7 n.2, 12.", "Id.", ["7", "12"]),
    (C + "Id. ¶¶ 7, 12 n.2, 14.", "Id.", ["7", "12", "14"]),
    (C + "Id. ¶¶ 7, 12 (stating 3 rules).", "Id.", ["7", "12"]),
    (C + "Paragraphs at Id. ¶¶ 7 and 12 hold otherwise.", "Id.", ["7", "12"]),
    (C + "Doe, 2001 ND 937, ¶¶ 7, 12.", "2001 ND 937, ¶¶", ["7", "12"]),
    (K + "Id. at 477, 480.", "Id.", ["477", "480"]),
    (K + "512 N.W.2d at 477, 480-81.", "512 N.W.2d at", ["477", "480-81"]),
    ("Koller v. State, 512 N.W.2d 470, 477, 480 (N.D. 1994).", "512", ["477", "480"]),
    ("Koller v. State, 512 N.W.2d 470, 477 n.3, 480 (N.D. 1994).", "512",
     ["477", "480"]),
])
def test_every_member_is_recorded(text, starts, values):
    assert _values(text, starts) == values


@pytest.mark.parametrize("text, starts", [
    (C, "2001 ND 937"),                                   # one pin, then a parallel
    (C + "Id. ¶¶ 7-9.", "Id."),                          # a range is one member
    (C + "Id. ¶ 7, 999 N.W.2d 9175.", "Id."),             # next reporter volume
    (C + "Id. ¶ 7, 2024 ND 156.", "Id."),                # next neutral cite
    (C + "Id. ¶ 7, 12 witnesses testified.", "Id."),      # prose
    (C + "Id. ¶¶ 7-9, 12 days later.", "Id."),           # prose after a range
    (C + "Id. ¶ 7. 12 witnesses testified.", "Id."),
    (C + "Id. ¶ 7; 12.", "Id."),                         # semicolon: new authority
    (K + "Id. at 477, 100 S. Ct. 1432.", "Id."),
    (K + "Id. at 477, 12.5 percent.", "Id."),
    (K + "Id. at 477 and 12 others.", "Id."),
])
def test_what_is_not_a_list(text, starts):
    assert _values(text, starts) == []


def test_members_index_the_scanned_text():
    text = C + "The rule is settled. Id. ¶¶ 7-9, 12."
    pp = preprocess_document_text(text)
    c = next(c for c in _scan(text) if c.raw_text.startswith("Id."))
    assert [pp[p.position:p.position + p.length] for p in c.pins] == ["7-9", "12"]


def test_nothing_else_about_the_citation_changes():
    c = next(c for c in _scan(C + "Id. ¶¶ 7, 12.") if c.raw_text.startswith("Id."))
    assert (c.raw_text, c.pinpoint, c.pin_paragraph) == ("Id. ¶¶ 7", "¶ 7", "7")


@pytest.mark.parametrize("pins", [
    "¶¶ 9, 12", "¶¶ 9, 12, 15", "¶¶ 9 and 12", "¶¶ 9, 12, and 15",
    "¶¶ 9-10, 12, 15-16",
])
def test_parallel_cite_links_across_the_list(pins):
    """Three members, or an "and", used to break the link to the N.W.2d cite."""
    by = {c.normalized: c for c in _scan(
        f"Interest of Roe, 2000 ND 922, {pins}, 999 N.W.2d 9175.")}
    assert by["2000 ND 922"].parallel_cites == ["999 N.W.2d 9175"]
    assert by["999 N.W.2d 9175"].parallel_cites == ["2000 ND 922"]
    assert by["999 N.W.2d 9175"].antecedent_name == "Interest of Roe"


@pytest.mark.parametrize("pins", ["¶¶ 11, 25", "¶¶ 9, 11, 25", "¶¶ 9 and 25"])
def test_parallel_cite_links_when_the_comma_after_the_list_is_missing(pins):
    by = {c.normalized: c for c in _scan(
        f"State v. Doe, 2000 ND 922, {pins} 999 N.W.2d 9175.")}
    assert by["2000 ND 922"].parallel_cites == ["999 N.W.2d 9175"]
    assert by["999 N.W.2d 9175"].antecedent_name == "State v. Doe"


def test_a_paragraph_break_after_a_list_is_not_a_missing_comma():
    by = {c.normalized: c for c in _scan(
        "State v. Doe, 2000 ND 922, ¶¶ 11, 25\n\n999 N.W.2d 9175 is another case.")}
    assert by["2000 ND 922"].parallel_cites == []


def test_semicolon_after_a_list_is_still_only_suspected():
    by = {c.normalized: c for c in _scan(
        "Interest of Roe, 2000 ND 922, ¶¶ 9, 12, 15; 999 N.W.2d 9175.")}
    assert by["2000 ND 922"].parallel_cites == []
    assert by["2000 ND 922"].suspected_parallel_cites == ["999 N.W.2d 9175"]


def test_exports_carry_the_list_only_when_there_is_one():
    cites = _scan(C + "Id. ¶¶ 7, 12.")
    pin = next(c for c in cites if c.raw_text.startswith("Id."))
    assert [p["value"] for p in to_legacy_dict(pin)["pins"]] == ["7", "12"]
    assert [p["kind"] for p in pin.to_dict()["pins"]] == ["paragraph"] * 2
    assert "pins" not in to_legacy_dict(cites[0])
    assert "pins" not in cites[0].to_dict()
