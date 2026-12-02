# 07 (T7): Intake, profile store, chat routing

**Time:** 17:00–17:25

**What to build:** intake(text) → proposed Profile where every value carries an evidence_span checked against the scrubbed text (fail → unknown); profile_store.merge (unknown/unconfirmed → applied + undo; confirmed → needs_confirm; bad span → rejected); chat routing: eligibility questions go to check_eligibility.

**Blocked by:** 04, 05

**Status:** done

- [x] merge rules unit-tested (apply / undo / needs_confirm / reject)
- [x] intake never infers gender/caste from names
- [x] eligibility question routed to rules
