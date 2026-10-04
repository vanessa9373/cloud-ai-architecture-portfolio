# Progress checklist

Legend: ✅ verified with evidence · 🟡 implemented, not yet verified · 📝 designed only · ⬜ not started

| Phase | Item | Status | Evidence |
|---|---|---|---|
| 0 | Outline audit (pattern-based, outline file not supplied) | 📝 | `docs/00-attachment-audit.md` |
| 0 | Architecture, acceptance criteria, roadmap, ADRs, assumptions | 📝 | `docs/01`–`03` |
| 1 | Schema (50 fields) and validator | ✅ | `evidence/phase-1/pytest.txt` |
| 1 | Deterministic 40-workload generator | ✅ | `evidence/phase-1/checksums.txt` |
| 1 | JSON/CSV import and round trip | ✅ | test `test_csv_round_trip_preserves_records` |
| 1 | Explain-back of Phase 1 components by you | ⬜ | |
| 2 | Dependency graph, cycles, 7R engine, confidence, overrides, waves | ⬜ | |
| 3 | Cost model and reports | ⬜ | |
| 4 | Terraform foundation (plan reviewed) | ⬜ | needs AWS answers + Terraform ≥ 1.10 |
| 5 | Guardrails with allow/deny evidence | ⬜ | needs authorization |
| 6 | Central logging verified | ⬜ | needs authorization |
| 7 | Representative workload and failure exercise | ⬜ | needs authorization |
| 8 | TAM deliverables and interview mastery checks | ⬜ | |
