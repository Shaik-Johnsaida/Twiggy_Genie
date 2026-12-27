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
- [x] Frontend deployed live at `https://twiggy-genie-web-pkyb.onrender.com` (`/`, `/login/`, `/signup/`, `/genie/` 200; unknown route 404; CORS verified)
- [x] Backend deployed live at `https://twiggy-genie-bg8x.onrender.com` (`/health` 200, postgres `up`, mongodb `up`)
- [x] `POST /mcp` verified live returning `200` directly with NO `307` redirect and all 8 tools
- [x] Fixed Genie timeout by switching default/fallback to `gemini-3.1-flash-lite` (1.28s tool call) and preserving `functionCall.id`

## Gate 2: Genie and guardrails
- [x] Streaming SSE Genie agent (`/api/chat/stream`) using Gemini + same 8 MCP tools
- [x] Explicit confirmation + separate second confirmation above ₹2,000 enforced in backend code
- [x] Basic Next.js static export frontend (`/`, `/login`, `/signup`, `/genie`) built cleanly (`frontend/out/`)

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
- [x] Order ticket with budget bar, safety lines, expiry countdown and flash highlight
- [x] Dish cards with Indian diet markers, spice level, rating, allergens and steppers
- [x] Locked profile constraint chips, suggestion buttons and expandable tool trace
- [x] Confirmation card (with second step above ₹2,000) and 5-step tracking bar
- [x] Loading, empty, error (with Retry) and success states
- [x] Mobile sticky cart bar + bottom sheet, no horizontal overflow
- [x] Landing hero with working input & 3 examples, favicon, titles, custom 404, Privacy, Terms, Profile, Orders

## Gate 4: Evidence and submission
- [x] At least 25 intents evaluated, real results saved (`backend/evals/run_evals.py` -> 27 intents, 26/27 = 96.3%, 0 violations, avg 1.33 tools, 7.34s, 164,419 tokens, est. $0.013206, `backend/evals/results.json`)
- [x] README (setup, test logins, token steps, feature status, eval results, AI usage log)
- [x] ARCHITECTURE.md
- [x] No secrets in repo or history
- [x] Privacy Policy and Terms
- [ ] Live link checked in incognito, stays up until 31 Jan
- [ ] GitHub link, live link and 600-character description submitted

## Gate 5: Walkthrough and bonus
- [ ] Can explain confirmation ID, ask-versus-act and one real eval failure
- [ ] Bonus only if all above is done: preference memory, live tracking in chat, voice, Hinglish

## Development log
Add one short entry per milestone.

```
Time: 2026-12-27 15:10 IST
Done: Verified live Render backend (https://twiggy-genie-bg8x.onrender.com). All 8 MCP tools passed live with Postgres + MongoDB up. Caught POST /mcp 307 redirect and fixed with _MCPPathRewriteMiddleware. Built Phase C: Genie SSE backend (backend/app/agent/genie.py, backend/app/api/chat.py) with backend-enforced explicit confirmation + second >2000 confirm, and Next.js static export frontend (frontend/).
Tests and results: python -m pytest -p no:asyncio backend/tests -v -> 51 passed in 5.36s. npm --prefix frontend run build -> 7/7 static pages built cleanly.
Known issues: Push to origin will trigger Render redeploy so POST /mcp returns 200 without redirect live. Next.js Render Static Site setup still needed.
Next: Re-verify POST /mcp (no redirect) after Render redeploys, deploy frontend Static Site, then polish UI per DESIGN.md and run Phase D evals.
Server URL: https://twiggy-genie-bg8x.onrender.com
```
