# SmartFlow RPA - CFPB Debt Collection Complaint Handling

Rule-based RPA pipeline (Python + Robot Framework) implementing the debt
collection complaint-handling process, per the approved BPMN diagrams and
six decision tables (DT-01 through DT-06).

This is the **RPA team's** part of the SmartFlow project (WP 3.1). The
LLM team and FastAPI/Backend team own the upstream classification and
data-bridging pieces - see `llm_output_schema.json` for the data contract
between teams (TODO: not finalized yet, see Open Items below).

## Project structure

```
keywords/     Robot Framework libraries + the action logic that wrapped.
              One *_actions.py / *_keywords.py pair per BPMN branch
              (e.g. intake, compliance, already_paid).
scripts/      One-off / data-generation scripts (mock data builders,
              batch classification runs). Not imported by Robot tests.
resources/    Shared lookup tables (e.g. routing_table.py).
tests/        Robot Framework test suites - one per branch/decision table.
data/         Source dataset (test_set_final.csv) and the SQLite case
              management DB (regenerated locally - see Setup).
output/       Generated mock data + run outputs (gitignored).
logs/         Runtime evaluation logs (gitignored).
archive/      Old/superseded files kept for reference, not active code.
```

## Setup

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Initialize the database (creates all case-management tables):
   ```
   python setup_db.py
   ```

3. Generate mock data for the Already Paid branch:
   ```
   python scripts/build_mock_data_v2.py
   ```

4. Set environment variables for real email sending (required for any
   test that sends a notification - intake, compliance):
   ```powershell
   $env:GMAIL_ADDRESS = "your.sending.account@gmail.com"
   $env:GMAIL_APP_PASSWORD = "your16charapppassword"
   $env:TEST_RECIPIENT_EMAIL = "test.mailbox@example.com"
   ```
   Never commit real credentials. See `keywords/email_utils.py` docstring
   for how to generate a Gmail App Password.

5. Run tests:
   ```
   python -m robot --outputdir tests/results tests/intake.robot
   python -m robot --outputdir tests/results tests/compliance_test.robot
   python -m robot --outputdir tests/results tests/already_paid_pipeline.robot
   ```

## Branch status

| Branch | Decision Table(s) | Status |
|---|---|---|
| Intake validation | DT-01 | Implemented |
| Compliance assessment | DT-03 | Implemented |
| Already Paid | DT-05 | Implemented |
| Identity Theft | DT-06 (Rules 1-2) | Not started |
| Harassment | DT-06 | Not started |
| Debt Not Owed | DT-04, DT-06 | Not started |

## Open items

- `llm_output_schema.json` - data contract between LLM/FastAPI team and
  RPA - not yet agreed with the other teams.
- `keywords/dt1_classifier.py` / `classify.py` currently only set
  `proceed_to_rpa=True` for the Already Paid branch - needs updating
  once other branches are implemented.
