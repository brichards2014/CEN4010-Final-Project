# Design changes from Assignment 2

Assignment 2 listed FR-5, FR-8 and FR-9 as described but not built. The prototype changes that scope.

| Change | Reason |
|---|---|
| FR-5 built. The confirmation names an appeals coordinator role. | Small to build and easy to test. |
| FR-9 built as a JSON report and a registrar view. | The acceptance rate of extracted facts is the main evidence of how the AI performs. |
| FR-8 stays unbuilt. The decision notice includes a reconsideration sentence. | A full reconsideration workflow needs policy decisions outside this course. |
| NFR-8 stays unbuilt. | Needs the university's approved encryption standard. |
| The reviewer's mapping is a choice of a statute or policy passage, or "no statutory basis found". | A fixed list keeps the mapping checkable and lets the Brief Template quote the exact text. |
| A calculation-error claim is queued for a records reviewer. A plain reviewer can escalate a case to that queue. | Implements the exception handling rule that escalation happens before the brief is finalized. |
| Records lookup is required before a calculation-error case can be completed. | Prevents a brief that lacks the record evidence for the claim. |
| Matching a listed category needs no description. | The existing process already handles those appeals. |
| FastAPI was replaced by Starlette. | FastAPI could not be installed in the build environment. |
| The statute and category text is a labeled paraphrase. | The official text could not be retrieved in the build environment. |
