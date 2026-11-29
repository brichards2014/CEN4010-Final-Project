# Traceability

Problem: students whose circumstance fits none of the 8 form categories have no way to appeal, and nothing organizes their information for a reviewer.

Status key: Built, Built (added), Not built.

| ID | Requirement (short) | Status | Code | Test |
|---|---|---|---|---|
| FR-1 | Open-ended "other" path, appeal accepted and stored | Built | `service.submit_case`, `api.meta` | `test_other_appeal_accepted_and_flagged_for_review`, `test_form_has_8_categories_plus_other` |
| FR-2 | Flag "other" for a reviewer, no auto-denial | Built | `service.submit_case` | `test_other_appeal_accepted_and_flagged_for_review` |
| FR-3 | Extract facts and passages with sources, no mapping | Built | `extraction/`, `service._run_extraction` | `test_no_mapping_or_outcome_in_extraction_output`, `test_rules_extract_*` |
| FR-4 | Reviewer accepts, edits, rejects and records mapping | Built | `service.dispose_item`, `complete_review` | `test_review_corrects_fact_and_enters_mapping_before_decision` |
| FR-5 | Named appeal contact in the confirmation | Built (added) | `config.contact_role`, `_student_view` | `test_other_appeal_accepted_and_flagged_for_review` |
| FR-6 | Calculation error goes to a reviewer with record access | Built | `service.submit_case`, `records_lookup` | `test_calc_error_goes_to_records_reviewer_queue`, `test_records_reviewer_lookup_required_for_calc_error_case` |
| FR-7 | Decision record with basis, rationale, reviewer, AI disposition | Built | `service.decision_record` | `test_decision_record_shows_basis_reviewer_and_ai_disposition` |
| FR-8 | Reconsideration path after new information | Not built (notice text only) | `config.reconsideration_note` | none |
| FR-9 | Report on listed vs exception volume and AI acceptance rate | Built (added) | `service.report` | `test_report_separates_routes_and_shows_ai_acceptance_rate` |
| NFR-1 | Human authority, no decision from unreviewed AI content | Built | `service.complete_review`, `decide` | `test_cannot_complete_with_pending_items`, `test_reviewer_cannot_decide` |
| NFR-2 | Decision record retention fields | Built | `service.decision_record` | `test_decision_record_shows_basis_reviewer_and_ai_disposition` |
| NFR-3 | Reach reviewer queue within 5 business days | Built | `service.add_business_days`, SLA flag | `test_business_days_skip_weekend`, `test_sla_states` |
| NFR-4 | Access only for authorized staff | Built (demo auth) | `access.py`, role checks | `test_student_sees_only_own_cases`, `test_decision_maker_view_has_no_items_or_documents` |
| NFR-5 | Plain language, passages labeled as quoted text | Built | `brief.py` | `test_brief_has_no_recommendation_and_no_student_name` |
| NFR-6 | Log exceptions and every extraction run | Built | `audit.py` | `test_audit_trail_records_each_step_in_order` |
| NFR-7 | AI items labeled as candidates | Built | `service._item_view` | `test_case_gets_items_and_status_ok` |
| NFR-8 | Encryption in transit and at rest | Not built | none | none |
| NFR-9 | Visible status for student and reviewer | Built | `_student_view`, `_staff_row` | `test_student_view_hides_items_and_documents` |
| NFR-10 | Citation Check before items reach the reviewer | Built | `citation.py` | `test_citation_check.py` (9 tests) |
| NFR-11 | Case reaches reviewer if extraction fails | Built | `service._run_extraction` | `test_extractor_crash_does_not_block_queue`, `test_ai_off_case_still_reaches_reviewer_with_raw_material` |

Validation plan from Assignment 2 section 8.3: all six tests are in `tests/test_validation_plan.py` and `tests/test_citation_check.py`.
