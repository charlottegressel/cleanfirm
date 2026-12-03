"""Regression tests on the bundled fictional data-center project (synthetic data).

They check that the toolkit reproduces the published demo results, so any
change that alters results is detected.
"""
from pathlib import Path

import numpy as np
import pytest

from cleanfirm import Finance, build_load, kpis, load_config, load_profile, solve
from cleanfirm.fast import aggregate
from cleanfirm.runner import run_one, run_reference
from cleanfirm.synthetic import make_site

PROJECT = Path(__file__).resolve().parents[1] / "projects" / "demo_datacenter"


@pytest.fixture(scope="module")
def cfg():
    return load_config(PROJECT)


def test_finance(cfg):
    f = Finance(cfg)
    assert abs(f.CRF - 0.0782) < 1e-3          # 6 % real, 25 years


def test_synthetic_is_reproducible(cfg):
    a = make_site(101)
    assert np.allclose(a.values, make_site(101).values)
    assert abs(a.wind.mean() - 0.40) < 1e-3 and abs(a.solar.mean() - 0.23) < 1e-3
    assert np.allclose(load_profile(cfg, 1).wind.values, a.wind.values)


def test_load_profile(cfg):
    D = build_load(cfg, load_profile(cfg, 1))
    assert len(D) == 8760 and abs(D.mean() - 300) < 1 and D.max() < 300 * 1.1


def test_reference(cfg):
    r = run_reference(cfg, 1)
    assert abs(r["annual_cost"] / 1e6 - 202.966) < 0.05
    assert abs(r["co2_t"] / 1e3 - 1051.4) < 1


def test_portfolio_matching(cfg):
    row, o, _ = run_one(cfg, 1, "P1", 0.8)
    assert abs(row["annual_cost"] / 1e6 - 224.616) / 224.616 < 0.002
    assert abs(row["hourly_matching"] - 0.8) < 1e-4


def test_off_grid_has_no_grid_flows(cfg):
    row, o, _ = run_one(cfg, 1, "P4", 0.9, step=2)
    assert row["grid_import_mwh"] < 1e-3 and row["export_mwh"] < 1e-3
    assert abs(row["hourly_matching"] - 0.9) < 1e-3


def test_fast_mode_close_to_full(cfg):
    row, _, _ = run_one(cfg, 1, "P1", 0.8, step=2)
    assert abs(row["annual_cost"] / 1e6 - 224.616) / 224.616 < 0.03


def test_fixed_design_reproduces_cost(cfg):
    prof = load_profile(cfg, 1)
    D = build_load(cfg, prof)
    p, d, w = aggregate(prof, D, 2)
    fin, c = Finance(cfg), cfg.costs("base")
    o = solve(d, c, p, fin, techs=["wind", "solar", "battery"], matching=0.8, weights=w, dt=2)
    fixed = {k: o[k] for k in ["Wcap", "Scap", "Pb", "Eb"]}
    o2 = solve(d, c, p, fin, techs=["wind", "solar", "battery"], matching=0.8, weights=w, dt=2, fixed_capacities=fixed)
    assert abs(o2["annual_cost"] - o["annual_cost"]) / o["annual_cost"] < 1e-4
