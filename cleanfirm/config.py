"""Load and validate a project configuration (``config.yaml``).

A project folder contains a ``config.yaml``; relative paths in it are resolved
against that folder. Sections: ``asset`` (what consumes power and when),
``reference`` (how it would be supplied otherwise), ``portfolios`` (renewable
alternatives to test), ``costs``, ``finance``, ``accreditation``,
``emissions``, ``data`` and ``analysis``. See docs/config_reference.md.
"""
from __future__ import annotations

import copy
from pathlib import Path

import yaml

TECH_ALIASES = {"wind": "wind", "solar": "solar", "battery": "bat", "bat": "bat",
                "hydrogen": "h2", "h2": "h2", "gas": "gas"}

REFERENCE_TYPES = ("grid", "grid_backup", "onsite_gas", "custom")

# generic defaults (real 2026 US$); any key can be overridden in costs.base
DEFAULT_COSTS = dict(
    wind_capex=1700, wind_fom=42, solar_capex=1400, solar_fom=22,
    bat_p=300, bat_e=200, bat_fom_frac=0.025, bat_life=15, bat_rte=0.86, bat_itc=0.30,
    ely_capex=1800, ely_eff=0.70, ely_life=15, h2s_capex=12.0, fc_capex=1500, fc_eff=0.55, fc_life=15,
    h2_itc=0.30, h2_fom_frac=0.03,
    gas_capex=1800, gas_fom=30, gas_vom=6.0, heat_rate=10.2, gas_price=4.50,
    backup_capex=900, backup_fom=10,
    custom_capex=0, custom_fom=0, custom_var=0,
    lmp_mult=1.0, import_adder=0.0, demand_charge=0.0, export_share=1.0, cap_price=100.0,
    carbon_price=0.0,
)
DEFAULT_ACCREDITATION = dict(wind=0.15, solar=0.10, battery=0.90, fuel_cell=0.95, gas=0.85, storage_hours=4)


class Config(dict):
    """Dictionary with helpers; ``root`` is the project folder."""

    def __init__(self, data: dict, root: Path):
        super().__init__(data)
        self.root = Path(root)

    def path(self, rel) -> Path:
        p = Path(rel)
        return p if p.is_absolute() else (self.root / p)

    def costs(self, case: str = "base") -> dict:
        c = dict(DEFAULT_COSTS)
        c.update(copy.deepcopy(self["costs"].get("base", {})))
        if case != "base":
            c.update(self["costs"].get(case, {}))
        acc = dict(DEFAULT_ACCREDITATION); acc.update(self.get("accreditation", {}))
        c["acc"] = acc
        em = self.get("emissions", {})
        c["gas_co2_t_per_mwh"] = em.get("gas_t_per_mwh", 0.0531 * c["heat_rate"])
        c["grid_co2"] = em.get("grid_t_per_mwh", 0.0)
        c["co2_t_per_mmbtu"] = em.get("gas_t_per_mmbtu", 0.0531)
        c["custom_co2"] = em.get("custom_t_per_mwh", 0.0)
        return c

    @property
    def asset(self) -> dict:
        return self["asset"]

    def portfolios(self) -> dict:
        return self["portfolios"]

    def results_dir(self) -> Path:
        d = self.path(self.get("outputs", {}).get("results", "results"))
        d.mkdir(parents=True, exist_ok=True)
        return d

    def figures_dir(self) -> Path:
        d = self.path(self.get("outputs", {}).get("figures", "figures"))
        d.mkdir(parents=True, exist_ok=True)
        return d


def load_config(path) -> Config:
    path = Path(path)
    if path.is_dir():
        path = path / "config.yaml"
    with open(path, encoding="utf-8") as f:
        cfg = Config(yaml.safe_load(f), path.parent)
    _validate(cfg)
    return cfg


def _validate(cfg: Config) -> None:
    for key in ["name", "asset", "reference", "portfolios", "data", "finance", "costs"]:
        if key not in cfg:
            raise ValueError(f"config is missing section '{key}'")
    if cfg["reference"].get("type") not in REFERENCE_TYPES:
        raise ValueError(f"reference.type must be one of {REFERENCE_TYPES}")
    if "load" not in cfg["asset"]:
        raise ValueError("asset.load is required")
    for name, pf in cfg["portfolios"].items():
        for t in pf.get("techs", []):
            if t not in TECH_ALIASES:
                raise ValueError(f"portfolio {name}: unknown technology '{t}'")
        if not pf.get("matching"):
            raise ValueError(f"portfolio {name}: give a list of hourly-matching levels, e.g. matching: [0.8, 0.9]")
