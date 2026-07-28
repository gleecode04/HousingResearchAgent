# Housing Research Agent

Agentic system that finds and ranks housing listings against a user's
price range, preferences, and free-text instructions.

## Core Flow

1. **Intake form** — price range (min/max), city, preference toggles
   (gym nearby, metro/transit access, walkability, safety, nightlife,
   grocery access, etc.), plus a free-text box for custom instructions
   ("must allow dogs", "avoid ground floor", "near a specific address").
2. **Search agent** — given structured filters + free-text intent, queries
   listing sources (Zillow/Redfin/Craigslist/Apartments.com — pick 1-2 to
   start, expand later) and geocodes results.
3. **Enrichment agent** — for each candidate, pulls nearby-POI data
   (transit stops, gyms, groceries) via a maps/places API and scores
   distance/quality per preference.
4. **Ranking agent** — produces multiple ranked lists, not one verdict:
   - Best Overall (weighted composite)
   - Best Price (cheapest within constraints)
   - Best per preference (Best for Transit, Best for Gym Access, ...)
   Weights are transparent and user-adjustable, not a black box.
5. **Report** — compiled output (table + short rationale per listing)
   explaining *why* each one ranked where it did, citing the actual
   distances/prices used.

Planned: a **research agent** (Reddit neighborhood context, qualitative
signal only) and an **outreach agent** (drafts landlord emails, human
approves before send). See `RESEARCH.md` for technical detail and
data-source strategy.

## Agentic Practices to Follow

- **Tool-using subagents, not one giant prompt.** Separate search,
  enrichment, and ranking into typed, independently testable steps.
- **Structured intermediate data.** Persist raw + enriched results
  (JSON) before ranking, so re-ranking never requires re-searching.
- **Deterministic scoring, LLM for judgment calls only.** Price/distance
  math is plain code; the LLM interprets free text and writes rationale.
- **Cite sources.** Every listing keeps its source URL and raw numbers
  behind its score — no unverifiable claims.
- **Graceful degradation.** One failed enrichment call flags that
  listing as partial, it doesn't drop the whole run.
- **Cost/rate-limit awareness.** Cache geocoding/POI lookups; batch
  requests where the provider allows it.

## Suggested Additions

- Save past searches to compare "this month vs last month."
- Let users pin/reject listings; future rankings learn from that.
- Commute-time preference (input a work/school address).
- Export ranked results as CSV/shareable link.

## Tech Notes

- Backend: Python, FastAPI, LangGraph. Frontend: Next.js/TypeScript
  (per web coding-style rules), calling the FastAPI backend over HTTP.
- LangGraph pipeline: `search_node → enrich_node → rank_node →
  rationale_node`, conditional edges for partial failure/retry — not a
  hardcoded linear chain. Nodes are plain typed functions (Pydantic
  in/out); the LLM only sits inside `rank_node`'s weight-hinting step
  and `rationale_node`.
- Graph state (`SearchState`) holds request/raw/enriched/scored data so
  any node can be re-run independently (e.g. re-rank without re-search).
- Long-running searches run as a background task, polled via job id.
- Keep the ranking engine (`backend/ranking/`) framework-agnostic and
  unit tested. Preferences/weights live in one Pydantic schema, mirrored
  by a TypeScript type on the frontend — don't let them drift.

## Workflow

- `PLAN.md` is the roadmap. Each step = one commit, ideally under
  150 lines of new code (300 max). Mark steps done in `PLAN.md` as
  you complete them — don't batch multiple steps into one commit.
- Follow this repo's TDD rule: test first, then implement.
