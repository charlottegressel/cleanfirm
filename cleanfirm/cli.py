"""Command-line interface.

    python -m cleanfirm make-synthetic projects/demo_datacenter
    python -m cleanfirm build-profiles projects/demo_datacenter
    python -m cleanfirm run            projects/demo_datacenter [--only S1 S3]
    python -m cleanfirm years          projects/demo_datacenter
    python -m cleanfirm tornado        projects/demo_datacenter
    python -m cleanfirm charts         projects/demo_datacenter
    python -m cleanfirm all            projects/demo_datacenter
"""
from __future__ import annotations

import argparse

from .config import load_config


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cleanfirm", description="Can this asset run on renewables? Portfolio vs reference supply")
    ap.add_argument("command", choices=["make-synthetic", "build-profiles", "run", "years", "tornado", "charts", "all"])
    ap.add_argument("case", help="project folder (containing config.yaml) or path to a config file")
    ap.add_argument("--only", nargs="*", help="restrict to these scenario names")
    ap.add_argument("--year", help="weather year for 'run' (default: data.base_year)")
    ap.add_argument("--step", type=int, default=1, help="time step in hours (1 = exact, 2-3 = fast)")
    a = ap.parse_args(argv)
    cfg = load_config(a.case)
    if a.command == "make-synthetic":
        from .synthetic import make_synthetic
        make_synthetic(cfg)
    if a.command == "build-profiles":
        from .profiles import build_profiles
        build_profiles(cfg)
    if a.command in ("run", "all"):
        from .runner import run_matrix
        run_matrix(cfg, year=a.year, only=a.only, step=a.step)
    if a.command in ("years", "all"):
        from .runner import run_years
        run_years(cfg, only=a.only, step=a.step if a.step != 1 else None)
    if a.command in ("tornado", "all"):
        from .runner import run_tornado
        run_tornado(cfg, step=a.step)
    if a.command in ("charts", "all"):
        from .charts import make_all
        make_all(cfg)


if __name__ == "__main__":
    main()
