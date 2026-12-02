"""Layout generator regression: DRC-clean (rule subset), LVS match, symmetric parasitics."""
import pytest

klayout = pytest.importorskip("klayout.db")

from ti_adc.circuits import comparator1g as C  # noqa: E402
from ti_adc.circuits import layout_cmp as LC  # noqa: E402

FINAL = C.CmpSizing(w_tail=8, w_in=8, w_latch_n=4, w_latch_p=4, w_reset=4, nf_big=4)
LAYOUTS = [(LC.CmpLayout, C.CmpSizing()), (LC.CmpLayoutSym, C.CmpSizing()), (LC.CmpLayoutSymFast, FINAL)]


@pytest.mark.parametrize("cls,sz", LAYOUTS)
def test_drc_clean_and_lvs_match(cls, sz):
    lay = cls(sz)
    assert sum(LC.drc(lay).values()) == 0
    ok, log = LC.lvs(lay)
    assert ok, log


@pytest.mark.parametrize("cls,sz", LAYOUTS[1:])
def test_symmetric_layouts_have_matched_parasitics(cls, sz):
    px = LC.pex(cls(sz))
    cg = px.c_ground
    for a, b in (("x", "y"), ("qp", "qn"), ("inp", "inn"), ("outp", "outn")):
        assert cg[a] == pytest.approx(cg[b], rel=0.05)

    def cc(a, b):
        return px.c_couple.get((a, b), px.c_couple.get((b, a), 0.0))
    assert cc("outp", "y") == pytest.approx(cc("outn", "x"), rel=0.05, abs=1e-18)
    assert cc("outn", "qp") == pytest.approx(cc("outp", "qn"), rel=0.05, abs=1e-18)


def test_extracted_junction_areas_follow_geometry():
    px = LC.pex(LC.CmpLayout())
    d = next(d for d in px.devices if d["W"] == pytest.approx(2.0) and d["kind"] == "n")
    assert d["AS"] > 0 and d["AD"] > 0 and d["PS"] > d["W"]
