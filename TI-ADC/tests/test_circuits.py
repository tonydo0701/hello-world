"""Circuit-flow tests. Netlist generation runs everywhere; simulations need
ngspice + SKY130_LIB (otherwise skipped)."""
import os
import shutil

import numpy as np
import pytest

from ti_adc.circuits import blocks as B
from ti_adc.circuits import devices as D
from ti_adc.circuits import pdk as PDK
from ti_adc.circuits import spice

SKY = PDK.sky130()
HAVE_SIM = shutil.which("ngspice") is not None and SKY.available()
needs_sim = pytest.mark.skipif(not HAVE_SIM, reason="ngspice and SKY130_LIB required")


def test_finfet_width_is_quantised_to_fins():
    p = PDK.finfet12_template()
    line = p.mos("m1", "d", "g", "s", "b", 1.0, 0.014)
    assert "nfin=21" in line and "w=" not in line


def test_fdsoi_has_back_gate_terminal():
    p = PDK.gf22fdx_template()
    line = p.mos("m1", "d", "g", "s", "b", 1.0, 0.02, bg="vbg")
    assert line.split()[1:6] == ["d", "g", "s", "b", "vbg"]


def test_wide_devices_are_split_into_parallel_copies():
    line = SKY.mos("m1", "d", "g", "s", "b", 120.0, 0.15)
    assert "w=40" in line and "m=3" in line


def test_fixed_cell_caps_are_paralleled():
    lines = SKY.cap("c1", "a", "b", 0, 0, "mom", mult=3).split("\n")
    assert len(lines) == 3 and all("cap_vpp" in ln for ln in lines)


def test_emit_only_writes_netlists(tmp_path):
    spice.EMIT_ONLY, spice.SAVE_DIR = True, str(tmp_path)
    try:
        with pytest.raises(spice.EmitOnly):
            B.fo4_delay(PDK.finfet12_template())
    finally:
        spice.EMIT_ONLY, spice.SAVE_DIR = False, None
    text = next(tmp_path.glob("*.cir")).read_text()
    assert "<NFET_LVT_MODEL>" in text and "tran" in text


@needs_sim
def test_mim_mismatch_matches_model_coefficient():
    cm = D.cap_mismatch(SKY, "mim", [(2, 2), (4, 4)], n_mc=80)
    assert cm.a_c * 100 == pytest.approx(2.8, rel=0.25)   # model file: 2.8 %*um


@needs_sim
def test_nmos_gmid_is_physical():
    c = D.gm_id(SKY, "n", 1, 0.15)
    assert 0.3 < c.vth < 1.0
    assert 20 < np.max(c.gm_id) < 45          # weak-inversion limit ~ 1/(n*Ut)


@needs_sim
def test_comparator_regenerates():
    r = B.comparator_delay(SKY, B.ComparatorDesign())
    assert 5e-12 < r.tau < 200e-12
    assert np.all(np.diff(r.t_delay) < 0)     # larger input -> faster decision
