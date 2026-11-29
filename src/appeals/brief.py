"""Rule based brief template. Fixed sections. No generated prose and no recommendation."""

from __future__ import annotations

from .knowledge import NO_BASIS


def build_brief(case: dict, knowledge, accepted: list[dict], record_lookup: dict | None, extraction_status: str, no_ai_facts: bool) -> dict:
    facts = [i for i in accepted if i["kind"] == "FACT"]
    passages = [i for i in accepted if i["kind"] == "PASSAGE"]
    basis = case["mapping_basis"]
    basis_text = "No statutory basis found by the reviewer." if basis == NO_BASIS else "%s: \"%s\"" % (basis, knowledge.passages[basis]["text"])
    lines = [
        "# Appeal brief %s" % case["ref"],
        "",
        "## Reason for review",
        "Filed as: %s." % ("a calculation or coding error claim" if case["calc_error_alleged"] else "a circumstance outside the 8 listed categories"),
        "",
        "## Facts confirmed by the reviewer (quoted source for each)",
    ]
    if facts:
        for f in facts:
            lines.append('- %s: %s. Source %s: "%s"' % (f["label"], f["edited_value"] or f["value"], f["source_ref"], f["excerpt"]))
    else:
        lines.append("- No AI facts confirmed. The reviewer worked from the documents directly.")
    lines += ["", "## Quoted statute and policy passages accepted by the reviewer"]
    if passages:
        for p in passages:
            lines.append('- %s (%s). Quoted text: "%s"' % (p["value"], p["source_ref"], p["excerpt"]))
    else:
        lines.append("- None.")
    lines += ["", "## Academic record summary"]
    if record_lookup:
        lines.append("- Total hours on record: %d" % record_lookup["total_hours"])
        for coded, hrs in sorted(record_lookup["hours_by_code"].items()):
            lines.append("- %s: %d hours" % (coded, hrs))
    else:
        lines.append("- Record lookup was not needed or not performed.")
    lines += [
        "",
        "## Reviewer mapping (entered by a person)",
        "Statutory basis: %s" % basis_text,
        "Rationale: %s" % case["mapping_rationale"],
        "",
        "## Completeness",
        "Extraction status: %s." % extraction_status,
        "",
        "## Decision",
        "No recommendation is made by this system. The decision maker decides.",
    ]
    return {
        "ref": case["ref"],
        "calc_error_alleged": bool(case["calc_error_alleged"]),
        "mapping_basis": basis,
        "no_ai_facts_confirmed": no_ai_facts,
        "facts": [
            {"label": f["label"], "value": f["edited_value"] or f["value"], "source_ref": f["source_ref"], "excerpt": f["excerpt"]}
            for f in facts
        ],
        "passages": [{"title": p["value"], "source_ref": p["source_ref"], "excerpt": p["excerpt"]} for p in passages],
        "record_lookup": record_lookup,
        "extraction_status": extraction_status,
        "markdown": "\n".join(lines),
    }
