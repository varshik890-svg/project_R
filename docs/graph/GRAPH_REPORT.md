# Graph Report - src  (2026-12-02)

## Corpus Check
- 15 files · ~7,874 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 219 nodes · 622 edges · 8 communities
- Extraction: 90% EXTRACTED · 10% INFERRED · 0% AMBIGUOUS · INFERRED: 64 edges (avg confidence: 0.95)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `88c1fe2e`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- schema.py
- llm.py
- retrieve.py
- profile_store.py
- capture.py
- normalise.py
- agent.py
- loader.py

## God Nodes (most connected - your core abstractions)
1. `Profile` - 23 edges
2. `_M` - 22 edges
3. `Record` - 21 edges
4. `_Run` - 17 edges
5. `Chunk` - 17 edges
6. `_complete()` - 15 edges
7. `AgentSession` - 13 edges
8. `ask()` - 13 edges
9. `chat()` - 13 edges
10. `match()` - 13 edges

## Surprising Connections (you probably didn't know these)
- `AgentSession` --uses--> `Index`  [INFERRED]
  src/harness/agent.py → src/harness/retrieve.py
- `AgentSession` --uses--> `Block`  [INFERRED]
  src/harness/agent.py → src/harness/schema.py
- `AgentSession` --uses--> `Chunk`  [INFERRED]
  src/harness/agent.py → src/harness/schema.py
- `AgentSession` --uses--> `Profile`  [INFERRED]
  src/harness/agent.py → src/harness/schema.py
- `AgentSession` --uses--> `ProfileUpdate`  [INFERRED]
  src/harness/agent.py → src/harness/schema.py

## Import Cycles
- None detected.

## Communities (8 total, 0 thin omitted)

### Community 0 - "schema.py"
Cohesion: 0.16
Nodes (28): _actual(), _block_category(), _check(), derive(), _enterprise_size(), eval_condition(), _evaluate(), _expired() (+20 more)

### Community 1 - "llm.py"
Cohesion: 0.17
Nodes (19): available_providers(), _cache_key(), _cache_load(), _call(), chat(), _complete(), _config(), _fake() (+11 more)

### Community 2 - "retrieve.py"
Cohesion: 0.14
Nodes (12): assert_verified(), RenderViolation, build_index(), chunk_payload(), chunk_text(), Index, tokens(), Chunk (+4 more)

### Community 3 - "profile_store.py"
Cohesion: 0.13
Nodes (14): _Extraction, _Fact, intake(), _amount(), check_span(), coerce(), confirm(), _enum() (+6 more)

### Community 4 - "capture.py"
Cohesion: 0.13
Nodes (11): _allowlist(), capture(), Captured, _client(), _extract(), _fetch(), is_allowed(), NotAllowed (+3 more)

### Community 5 - "normalise.py"
Cohesion: 0.18
Nodes (15): check(), _check_clean(), _check_containment(), _check_numbers(), _context(), expand_to_sentence(), negator_classes(), normalise() (+7 more)

### Community 6 - "agent.py"
Cohesion: 0.17
Nodes (10): AgentSession, ask(), _parse_claims(), _profile_line(), _Run, answer(), route(), _words() (+2 more)

### Community 7 - "loader.py"
Cohesion: 0.19
Nodes (15): _allowlist(), check_blocks(), check_record(), _has_number(), load_blocks(), _load_record(), load_records(), main() (+7 more)

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Profile` connect `schema.py` to `profile_store.py`, `agent.py`?**
  _High betweenness centrality (0.070) - this node is a cross-community bridge._
- **Are the 15 inferred relationships involving `Profile` (e.g. with `AgentSession` and `_profile_line()`) actually correct?**
  _`Profile` has 15 INFERRED edges - model-reasoned connections that need verification._
- **Should `retrieve.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1402116402116402 - nodes in this community are weakly interconnected._
- **Why does `Record` connect `schema.py` to `retrieve.py`, `agent.py`, `loader.py`?**
  _High betweenness centrality (0.066) - this node is a cross-community bridge._
- **Are the 15 inferred relationships involving `Record` (e.g. with `AgentSession` and `check_blocks()`) actually correct?**
  _`Record` has 15 INFERRED edges - model-reasoned connections that need verification._
- **Should `profile_store.py` be split into smaller, more focused modules?**
  _Cohesion score 0.13227513227513227 - nodes in this community are weakly interconnected._
- **Why does `_Run` connect `agent.py` to `schema.py`, `retrieve.py`, `profile_store.py`?**
  _High betweenness centrality (0.048) - this node is a cross-community bridge._