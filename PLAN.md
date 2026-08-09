# Plan

Each unchecked box is one commit. Keep commits small (≤150 lines new
code typical, 300 max). Check the box and add a one-line note when done.

## Phase 0 — Setup
- [ ] Scaffold backend (Python, FastAPI, Poetry/uv, LangGraph dep)
- [ ] Scaffold frontend (Next.js + TypeScript, per web coding-style rules)
- [ ] Add lint/format/typecheck tooling both sides + pre-commit hook wiring
- [ ] Define shared schema: Pydantic models (`Preferences`, `PriceRange`,
      `Listing`, `ScoredListing`) mirrored as TS types

## Phase 1 — Intake Form
- [ ] Build preferences form (price range, city, toggle preferences)
- [ ] Add free-text custom-instructions field
- [ ] Client-side validation + submit → `POST /searches` (`SearchRequest`)

## Phase 2 — LangGraph Skeleton + Search Node
- [x] Define `SearchState` and build the graph shell (nodes as stubs, edges wired)
- [x] Pick one listing source, write adapter behind a `ListingSource` interface
      (`MockListingSource` fixture stub — real provider still open, see RESEARCH.md)
- [x] Implement `search_node`: `SearchRequest` → raw `Listing[]`
- [x] Persist raw results (JSON) per search run, with source URLs

## Phase 3 — Enrichment Node
- [x] Geocode listings (cache results) - Implemented GeocodingCache with file-based persistence
- [x] Integrate places/maps API for transit, gym, grocery, etc. proximity - MockGeoEnrichmentProvider with plausible fixtures
- [x] Handle partial-failure per listing (flag, don't drop) via conditional edge - Graceful degradation with enrichment_failed flag

## Phase 4 — Ranking Node
- [x] Deterministic scoring functions (price, distance-based preference scores) - price_score and distance_score with graceful None/enrichment_failed handling
- [x] Composite "Best Overall" weighting (user-adjustable weights) - RankingWeights model with normalization, composite_score function
- [x] Per-preference leaderboards ("Best for Transit", etc.) - ListingRanker produces best_overall, best_price, and per-preference boards
- [x] Unit tests for scoring edge cases (missing data, ties, empty results) - 29 comprehensive tests, all passing

## Phase 5 — Rationale Node (LLM Layer)
- [x] Parse free-text custom instructions into structured filter/weight hints -
      rule-based keyword parser (RuleBasedFreeTextParser) behind a swappable
      FreeTextParser interface, same adapter pattern as ListingSource/
      GeoEnrichmentProvider; boosts rank_node's weights, no LLM call yet
- [x] Generate per-listing rationale text citing real numbers - deterministic
      citation of price + requested-preference distances (transit/gym/grocery);
      no LLM call yet
- [x] Guard against hallucinated claims (rationale must reference stored data only) -
      missing/failed enrichment data is stated as "unavailable", never guessed

## Phase 6 — API + Report UI
- [ ] Background job endpoints: `POST /searches`, `GET /searches/{id}`,
      `POST /searches/{id}/rerank` (re-run rank+rationale nodes only)
- [ ] Results view: Best Overall, Best Price, per-preference tabs
- [ ] Listing detail view with rationale + source link
- [ ] Adjustable weights UI that re-ranks without re-searching

## Phase 7 — Polish
- [ ] Save/compare past searches
- [ ] Pin/reject listings feedback loop
- [ ] Commute-time preference input
- [ ] CSV/shareable export
- [ ] E2E tests for golden path (per testing rules)
