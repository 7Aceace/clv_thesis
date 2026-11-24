# clv-thesis

This repository holds the customer lifetime value pipeline of the thesis in `docs/ApprovedThesis.pdf`. The pipeline runs in stages. Each stage has a specification, a code walkthrough and a checklist in `docs/CLV_Kit_Documents_PDF_and_Word/pdf/`, and `docs/CLV_Kit_Documents_PDF_and_Word/READ_ME_FIRST.txt` gives the reading order.

## Rules

`CONTRIBUTING.md` holds the rules for every change. Seller data, database files and keys never enter this repository: they live under `~/thesis-data` and `~/thesis-secrets`, and the pre-commit hook refuses data files.

## Setup

Development laptops run Linux, macOS or Windows Subsystem for Linux 2.

```text
git clone <repository URL> clv-thesis
cd clv-thesis
git config core.hooksPath .githooks
conda-lock install -n clv-thesis conda-lock.yml
conda activate clv-thesis
pip install -e . --no-deps
```

## Checks

Run these in order before every pull request:

```text
ruff format --check .
ruff check .
lint-imports
pytest -q -m "not local_data"
```
