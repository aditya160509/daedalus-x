"""FORGE with the World Finals 2026 technical regulations (10 Feb 2026 edition).

Checks the limits that differ from India NF 2025-26 and the two rules World Finals adds.
"""

from __future__ import annotations

from daedalus import forge


def _book():
    return forge.load_rulebook(forge.RULEBOOKS["world-finals-2026"])


def _rule(book, rid):
    return next(r for r in book["rules"] if r["id"] == rid)


def test_world_finals_book_loads_with_its_extra_rules():
    book = _book()
    ids = {r["id"] for r in book["rules"]}
    assert {"T4.4.6", "T7.14"} <= ids
    assert len(book["rules"]) == len(forge.load_rulebook(forge.RULEBOOKS["india-nf-2025-26"])["rules"]) + 2


def test_world_finals_limits_that_differ_from_india():
    book = _book()
    assert _rule(book, "T3.6")["min"] == 48.0
    assert _rule(book, "T5.5")["min"] == 3.0
    assert _rule(book, "T7.2.2")["min"] == 34.0
    assert _rule(book, "T7.4.1")["min"] == 12.0
    assert _rule(book, "T7.4.2")["min"] == 15.0


def test_every_world_finals_rule_cites_a_page():
    for r in _book()["rules"]:
        assert r["page"], r["id"]
