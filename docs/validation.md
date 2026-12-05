# Validation

Run `python -m pytest -q`. Last result: 80 passed.

| Assignment 2 test | Test | Result |
|---|---|---|
| Citation | `test_citation_every_shown_item_is_found_in_its_source` | Pass |
| Withholding | `test_withholding_invented_citation_is_withheld_and_logged` | Pass |
| No mapping | `test_no_mapping_or_outcome_in_extraction_output` | Pass |
| Review | `test_review_corrects_fact_and_enters_mapping_before_decision` | Pass |
| AI off | `test_ai_off_case_still_reaches_reviewer_with_raw_material` | Pass |
| Audit | `test_decision_record_shows_basis_reviewer_and_ai_disposition` | Pass |

Three synthetic cases from the validation plan:
- Typical case: `to_decision` flow in `test_review_decision.py` and `scripts/demo_walkthrough.py`.
- Calculation-error case: `test_records_reviewer_lookup_required_for_calc_error_case`.
- Unreadable attachment: `test_unreadable_attachment_flagged`.

Observed behavior from `python scripts/demo_walkthrough.py`: the typical case produced 10 proposed items with 0 withheld, the reviewer edited 1 fact and accepted 4, and the registrar report showed an acceptance rate of 1.0 on 5 facts. One sample is too small to say anything about extraction quality.

Sample data: `tests/test_sample_data.py` submits each file in `data/sample/` and checks its routing and extraction status.
