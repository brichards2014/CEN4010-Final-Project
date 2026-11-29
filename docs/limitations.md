# Limitations

- Policy text in `knowledge_base.json` is a labeled paraphrase. Replace it with the official text of Fla. Stat. 1009.286, the FAU policy and the FAU form's 8 categories before any real use. The category keys are placeholders for the form's real categories.
- Authentication is a bearer token per demo user. A real deployment needs single sign-on.
- Encryption in transit and at rest is not implemented (NFR-8). Use TLS and encrypted storage in a real deployment.
- Only text attachments are read. PDFs and images are stored by name and flagged unreadable. OCR is not included.
- The Citation Check confirms that a quote exists in its source. It does not confirm the fact is correct. The reviewer checks that.
- Passage retrieval uses word overlap. It can miss a relevant passage. The reviewer can still choose any statute or policy passage as the basis.
- The rules extractor finds hours, terms, dates, course codes and keyword circumstances. It does not understand context.
- The LLM extractor was tested only with a mock transport. It was not run against the live API in the build environment.
- The reconsideration path (FR-8) is a notice sentence, not a workflow.
- The academic record is synthetic sample data.
- SQLite and a single process. No concurrency control beyond SQLite locks.
- The API calls the extractor inside the request. A slow LLM call delays that request. The timeout is 30 seconds.
