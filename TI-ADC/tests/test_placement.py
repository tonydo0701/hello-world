"""PCell-based placement regression: DRC-clean, symmetric, common-centroid input pair."""
import pytest

pytest.importorskip("klayout.db")

from ti_adc.circuits import layout_cmp as LC  # noqa: E402
from ti_adc.circuits import placement as PL  # noqa: E402


@pytest.fixture(scope="module")
def pl():
    return PL.place()


def test_placement_is_drc_clean(pl):
    assert sum(LC.drc(PL.flat_view(pl)).values()) == 0


def test_every_unit_has_its_mirror_partner(pl):
    assert all(r["ok"] for r in PL.symmetry_report(pl))


def test_input_pair_is_common_centroid(pl):
    c = PL.centroids(pl)
    assert c["m1"].distance(c["m2"]) < 1e-3
    assert abs(c["m3"].x + c["m4"].x) < 1e-3          # mirror pair


def test_abutment_only_between_equal_nets():
    plan = PL.plan_rows()
    for units in plan["rows"].values():
        for a, b in zip(units, units[1:]):
            if PL.can_abut(a, b):
                assert a.column_nets()[-1] == b.column_nets()[0]


def test_abstract_reports_pins_of_a_pcell():
    import klayout.db as db
    ly = db.Layout()
    ly.dbu = PL.DBU
    ab = PL.read_abstract(ly, PL.pcell_mos(ly, "n", 2.0, 0.15, 2))
    assert len(ab.pins["S"]) == 2 and len(ab.pins["D"]) == 1 and len(ab.pins["G"]) == 2
