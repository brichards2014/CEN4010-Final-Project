# Sample data

All files are synthetic. They contain no real student, record or document.

| File | Expected result |
|---|---|
| `appeal_other_medical.json` | Routed to the reviewer queue. Extraction proposes facts and passages. |
| `appeal_calc_error.json` | Routed to the records reviewer queue. Record lookup is required before review is completed. |
| `appeal_listed_category.json` | Routed to the existing Registrar process. |
| `appeal_unreadable_attachment.json` | Routed to the reviewer queue. The PDF is flagged unreadable and extraction is marked incomplete. |

Submit one with the server running (`python -m appeals --demo`):

```
curl -s -X POST http://127.0.0.1:8000/api/cases \
  -H "Authorization: Bearer demo-student-ava" \
  -H "Content-Type: application/json" \
  -d @data/sample/appeal_other_medical.json
```

The test `tests/test_sample_data.py` submits every file and checks the expected result.
