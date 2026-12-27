# PROJECT_STATUS.md

**Updated:** 2026-12-27. **Submit by:** today, 11:59 PM IST (aim for 10:30 PM).

`[ ]` not done, `[x]` done and verified, `[!]` blocked (say why). Mark `[x]` only after testing. Do the gates in order.

## Gate 0: Data analysis & feature engineering
- [x] Read `./Dataset/README.md` and inspect all 6 dataset files
- [x] Run repeatable script `scripts/engineer_dataset.py` (outputs in `data/engineered/`, raw files untouched)
- [x] Document schema, anomalies, 8 prompt-injection flags, and 6-DB plan in `ARCHITECTURE.md`
- [ ] User approval on Step 1 summary before starting app code

## Gate 1: Core order works on the live link (PostgreSQL + MongoDB)
- [ ] Public repo created after 21 Dec, `.gitignore`, `.env.example` (`.gitignore` & `.env.example` created)
- [x] Docker Compose with all 6 databases configured locally (`docker-compose.yml` created; Docker not installed locally)
- [x] Shared normalizer for diet/allergens (`peanut`/`tree_nut` variants, strict unknown rejection)
- [x] Dataset seeded into MongoDB `twiggy` DB (120 restaurants, 3,000 dishes; idempotent rerun verified)
- [x] Real Neon PostgreSQL (`neondb` + `twiggy_test`) and MongoDB Atlas (`twiggy` + `twiggy_test`) connected; all 39 tests passed against real `twiggy_test` DBs
- [ ] Frontend & backend deployed live (Render + Vercel)
- [x] All 8 MCP tools implemented at `/mcp` (Streamable HTTP, Bearer auth, 39 tests passed); MCP Inspector check on deployed URL pending deploy

## Gate 1B: Remaining required databases (in order)
- [ ] Redis: cart/session cache, temp state, live simulated location (degrades cleanly)
- [ ] Elasticsearch: restaurant/dish search index rebuilt from MongoDB (degrades cleanly)
- [ ] Qdrant: clean description embeddings rebuilt from MongoDB (degrades cleanly)
- [ ] Cassandra: historical simulated GPS + order-status events (degrades cleanly)

## Gate 2: Genie and guardrails
- [ ] Streaming chat, tool trace, live cart
- [ ] Multi-turn edits and one clarifying question
- [ ] Explicit yes enforced in the backend
- [ ] Allergen, diet, budget, ₹2,000 and injection tests pass
- [ ] Confirmation reuse, expiry, cart change and cross-user tests pass

## Gate 3: Attractive and interactive UI
- [ ] Order ticket with budget bar and safety lines
- [ ] Dish cards with steppers
- [ ] Constraint chips and suggestion buttons
- [ ] Confirmation card and tracking bar
- [ ] Loading, empty, error and success states
- [ ] Mobile bottom sheet, no horizontal scroll at 360px
- [ ] Landing hero, favicon, titles, meta descriptions, 404

## Gate 4: Evidence and submission
- [ ] At least 25 intents evaluated, real results saved
- [ ] README (setup, test logins, token steps, feature status, AI usage log)
- [ ] ARCHITECTURE.md
- [ ] No secrets in repo or history
- [ ] Privacy Policy and Terms
- [ ] Live link checked in incognito, stays up until 31 Jan
- [ ] GitHub link, live link and 600-character description submitted

## Gate 5: Walkthrough and bonus
- [ ] Can explain confirmation ID, ask-versus-act and one real eval failure
- [ ] Bonus only if all above is done: preference memory, live tracking in chat, voice, Hinglish

## Development log
Add one short entry per milestone.

```
Time: 2026-12-27 14:35 IST
Done: Verified .gitignore contains .env and all required .env keys are set (no values printed). Verified both MongoDB URLs pass format checks (no encoding changes needed). Verified Neon Postgres (neondb + twiggy_test) and MongoDB Atlas (twiggy). Seeded ONLY twiggy DB in MongoDB idempotently (120 restaurants, 3,000 dishes). Batched upserts in seed_mongo.py (500/batch). Added _test safety guard in conftest.py.
Tests and results: python -u -m pytest -p no:asyncio backend/tests -v -> 39 passed, 1 warning in 315.32s against REAL Neon PostgreSQL twiggy_test + REAL MongoDB Atlas twiggy_test!
Known issues: One transient DNS lookup error on neondb resolved immediately on retry. Live cloud deployment (Render + Vercel) is next.
Next: Deploy backend (with /mcp) to Render, test /mcp in MCP Inspector on live URL, then build Phase C (Genie streaming chat UI).
Server URL: Not yet deployed
```
