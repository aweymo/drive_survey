# setup

python3 -m venv .venv
source .venv/bin/activate

## survey

python script.py (file path)

## offload
- Collects the drive's contents into the B folder in the repo

python script_b.py (file path)

## consolidate
- This copies `B/` onto the target drive and writes a verification report to C folder

python script_c.py (file path)

deactivate


## Repo layout

drive_survey/
├── script.py          # survey a drive, log to A/drive_survey.csv
├── script_b.py         # copy a drive's contents into B/
├── script_c.py          # migrate B/ to target drive, verify, report in C/
├── requirements.txt
├── setup.md
├── A/                  # CSV log of all surveyed drives (grows over time)
├── B/                  # staging area — collected drive contents
└── C/                  # markdown migration verification reports
