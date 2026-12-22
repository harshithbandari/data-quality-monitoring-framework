# Claude Code independent review task

Run this on the extracted repository in Claude Code. It has not yet been executed with Claude; do not fabricate a review log.

You are the independent reviewer of this warehouse data quality framework. Read `rules.json`, `dq/`, tests, incident runbook and exports. Execute local tests and GX integration. All data is synthetic. Do not access or upload secrets or real data, deploy paid cloud resources, change thresholds silently, or invent test results.

1. Read the aggregate-only `examples/table_profile.json` (regenerate with `python -m dq.profile --snapshot artifacts/snapshots/2026-12-21 --output examples/table_profile.json`). Profile synthetic tables using column data types, row counts, null/duplicate ratios, range and max timestamps; do not include row-level PII.
2. Propose three additional rules with concrete thresholds, domain rationale, implementation in the existing config or a reviewed patch, positive/negative fixtures, and failure handling. Separate assumptions from confirmed business requirements.
3. Draft incident-response steps for each and identify false positive/false negative risks.
4. Save results to `docs/claude-suggestions.md` with actual date, prompt/model version if known, suggestion, rationale, weaknesses, and review decision. Mark suggestions as pending until Harshith reviews and tests them.
5. Run the tests. Provide exact command, result, failing tests if any, limitations, and a concise diff. Do not claim this is production monitoring.

Human review checklist: approve only rules with explicit business semantics; verify thresholds against profile and edge cases; test invalid data; document rejected/edited suggestions and why. Retain original output and actual manual review record. 
