from gpucost.engine import PRICES
from gpucost.price_check import compare


def page(changes=()):
    changes = dict(changes)
    return "".join(f"{g['name']}\n$\n{changes.get(k, g['sec']):.6f}\n" for k, g in PRICES["modal"]["gpus"].items())


def test_matching_page_reports_nothing():
    assert compare(page()) == []


def test_changed_and_missing_prices_are_reported():
    assert "Nvidia T4" in compare(page({"T4": 0.0002}))[0]
    assert len(compare("")) == len(PRICES["modal"]["gpus"])
