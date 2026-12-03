# Contributing

Thanks for your interest in `cleanfirm`. Issues and pull requests are welcome.

## Good first contributions
* a new project built on public data (see `docs/new_project.md`);
* parsers for other price or weather formats in `cleanfirm/profiles.py`;
* new technologies or options (demand flexibility, long-duration storage, other reference supplies);
* documentation fixes and clearer explanations.

## Workflow
1. Fork and create a branch.
2. `pip install -e ".[app,test]"`.
3. Keep changes focused; add or update a test in `tests/` when behaviour changes.
4. Run `pytest -q`. If a change intentionally alters demo results, rerun `python -m cleanfirm all projects/demo_datacenter`, update the expected values in `tests/test_demo.py` and the tables in `README.md` and the demo README, and explain why in the pull request.
5. Describe the change and its effect on results in the pull request.

## Data and confidentiality
Do not commit raw third-party data (`data/raw/` is ignored), credentials, or material from confidential proceedings. Public projects must cite the public source of every input in an `ASSUMPTIONS.md`.

## Style
Plain Python, NumPy/pandas, type hints where helpful, docstrings on public functions. Configuration over code: anything project-specific belongs in `config.yaml`.
