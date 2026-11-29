# AI assistance record

Tools: Claude (Anthropic) was used to plan, write code, write tests and draft documentation. The author reviewed the output.

## What AI produced
- Initial code for intake, extraction, Citation Check, workbench, brief template and tests.
- First drafts of the README and design documents.

## Outputs revised or rejected

| Output | Problem | Resolution |
|---|---|---|
| First build used a different project (law-office follow-up tracker) | Did not match Assignment 2 | Rejected and rebuilt for the excess-hours appeal project |
| Second plan routed calculation-error cases to the existing process | Assignment 2 sends them to a reviewer with record access (FR-6) | Corrected after re-reading the assignment. Tests added. |
| Mapping chosen from the 8 form categories | The project handles circumstances outside those categories | Changed to a statute or policy passage chosen by the reviewer |
| FastAPI | Not installable in the build environment | Replaced by Starlette |
| httpx test client | Not installable | Wrote a small ASGI test client |
| Statute text from web search | Official site not reachable. Summary source forbade verbatim use. | Labeled paraphrase. Listed as a limitation. |

## Rules applied to the AI component
- It proposes facts and passages only. It never sets a mapping, status or outcome.
- Output is untrusted. Invalid, unlabeled or non-verbatim items are dropped or withheld.
- The reviewer sees only items that pass the Citation Check.
- The API key comes from the environment and is never stored.

## Author checks
- AUTHOR TO COMPLETE: what you ran, what you changed and what you decided yourself.
