"""cleanfirm: hourly capacity-expansion toolkit to test whether an asset
(data center, industrial load, peaking plant...) can be supplied by wind,
solar and storage, compared with its reference supply (grid, gas, other)."""
from .config import load_config
from .finance import Finance, compare_to_reference, kpis
from .load import build_load, firm_requirement
from .optimize import solve
from .profiles import load_profile
from .reference import reference_supply

__version__ = "2.0.0"
__all__ = ["load_config", "Finance", "kpis", "compare_to_reference", "build_load", "firm_requirement",
           "solve", "load_profile", "reference_supply"]
