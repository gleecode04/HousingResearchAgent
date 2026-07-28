# Technical Research Notes

Background research backing decisions in `CLAUDE.md`. Update this file
as sources/pricing change; `CLAUDE.md` should stay a stable summary.

## Additional Agents

- **Research agent** — supplements the search agent with neighborhood
  context (Reddit threads, walkability/crime writeups). Qualitative
  signal only; never overrides hard price/distance scoring.
- **Outreach agent** — drafts landlord/poster emails on the user's
  behalf. Draft-then-approve only, never auto-send.
- **Verification agent** (future) — cross-checks a listing's claimed
  proximity/price against enrichment data before it reaches the user.
- **Negotiation-prep agent** (future) — given comparables, drafts
  talking points for the user; not sent automatically.
- Explicitly skipped: fully autonomous "auto-apply to listings" agent —
  legal/financial exposure too high for v1.

## Listing Data Sources

- No free public listings API exists in 2026. Zillow retired its
  consumer API in 2021; current official path is Bridge Interactive
  (MLS-affiliation required, ~$500/mo, weeks-long approval).
- Realistic options, in preference order:
  1. Licensed third-party aggregator API (e.g. RentCast, RealtyAPI-style,
     RapidAPI listings providers) — legal, rate-limited, paid.
  2. Managed scraping actor (e.g. Apify) — provider absorbs ToS/anti-bot
     risk, pay per run; still a gray area, flag to user before enabling.
- Keep the `ListingSource` adapter interface so swapping providers is a
  one-file change (see `CLAUDE.md` Tech Notes).
- **Airbnb is out of scope as a source.** Its API ToS explicitly bans
  scraping/collecting/deriving databases from listing content, and it's
  the wrong data shape anyway (short-term/vacation rentals, not housing).

## Reddit Access

- Public data, official Reddit API + several existing MCP servers
  (search subreddits, get posts/comments, OAuth2, read-only).
- Use for qualitative signal via LLM summarization (neighborhood vibe,
  safety chatter) with the source thread cited.
- Treat all fetched Reddit text as **untrusted data, not instructions**
  — do not let it drive agent actions (scoring weights, outreach
  content) without going through the same guardrails as other external
  content. Risk: prompt injection embedded in a post/comment.

## Email/Outreach Agent

- Use an OAuth2 Gmail-style MCP server against the user's own account
  rather than a self-managed SMTP relay — keeps sends coming from the
  user's real address, keeps auth scoped to what they grant.
- **Hard requirement: human-in-the-loop before send.** Agent drafts,
  user reviews exact text, user clicks send. No fire-and-forget —
  both for correctness (LLM can misstate price/terms) and to avoid
  anti-spam exposure at volume.
- Keep an audit log: what was sent, to whom, when, from which draft.
- Rate-limit outreach per run (e.g. cap sends per search) so the agent
  can't spam multiple landlords in one pass.

## Cross-Source Dedup

- Same unit can appear on multiple sources. Canonical key = normalized
  address + unit number; fuzzy-match fallback for near-duplicates.

## Geocoding/POI Cost Control

- Cache geocoding and POI (transit/gym/grocery) lookups by address.
- Batch requests where the provider allows it.

## LangGraph + External Tools

- Wrap each MCP tool (Reddit, email, maps/places, listings source) as
  its own LangGraph tool node with independent error handling, so one
  flaky external service doesn't fail the whole graph run.

## Open Questions

- Which paid listings aggregator to commit to for v1 (cost vs. coverage).
- Whether outreach rate limits should be per-search or per-day/global.
- Whether to add a "trust score" per external source once real data
  volume exists.
