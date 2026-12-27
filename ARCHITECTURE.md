# ARCHITECTURE.md — Twiggy Genie

## 1. System Overview

Twiggy Genie connects three interfaces to one authoritative business-logic layer:
1. **Twiggy Commerce API** (FastAPI) — owns auth, profiles, catalogue reads, carts, order preview/placement, status simulator, and all safety checks.
2. **Twiggy MCP Server** (`/mcp`, Streamable HTTP, Official Python MCP SDK) — exposes exactly 8 typed tools with per-user Bearer authentication.
3. **Genie Web App** (Next.js + React + TypeScript + Tailwind, SSE) — streaming chat, visible tool trace, live order ticket cart.

```mermaid
flowchart LR
    U[User / Genie Web App] -->|HTTP + SSE| API[FastAPI Commerce API]
    MCPClient[External MCP Client] -->|Streamable HTTP + Bearer| MCP[MCP Server /mcp]
    MCP --> SVC[Shared Business Services]
    API --> SVC
    SVC --> PG[(PostgreSQL: Auth, Carts, Orders, Confirmations)]
    SVC --> MG[(MongoDB: Restaurant & Menu Catalogue)]
    SVC -.cache.-> RD[(Redis: Cache & Live Location)]
    SVC -.search.-> ES[(Elasticsearch: Search Index)]
    SVC -.semantic.-> QD[(Qdrant: Clean Embeddings)]
    SVC -.events.-> CS[(Cassandra: GPS & Status History)]
    MG -->|rebuild| ES
    MG -->|rebuild| QD
```

---

## 2. Six-Database Architecture & Source-of-Truth Rules

| Database | Responsibility | Source of Truth? | Hosted Option (Available through 31 Jan) |
| --- | --- | --- | --- |
| **PostgreSQL** | Users, profiles, carts, cart items, orders, order items, confirmation IDs | **YES** (users, carts, orders, confirmations) | Neon (free tier) or Supabase (free tier) |
| **MongoDB** | Restaurant and menu catalogue documents (`R001`–`R120`, `D0001`–`D3000`) | **YES** (catalogue, prices, allergens, diet, `is_open`) | MongoDB Atlas M0 free tier |
| **Redis** | Cart cache, session cache, temporary state, live simulated rider location | No (cache only) | Upstash Redis free tier |
| **Elasticsearch** | Restaurant and dish full-text/filtered search index (rebuilt from MongoDB) | No (derived index) | Elastic Cloud serverless trial or self-hosted / Bonsai |
| **Qdrant** | Vector embeddings of **cleaned** restaurant & dish descriptions (rebuilt from MongoDB) | No (derived index) | Qdrant Cloud 1GB free cluster |
| **Cassandra** | Historical delivery GPS points (labelled `simulated: true`) and order-status events | No (append-only history) | DataStax Astra DB free serverless tier |

**Mandatory Safety Rules:**
- PostgreSQL is the sole truth for carts, orders, and confirmation IDs; Redis is cache only.
- Elasticsearch and Qdrant are rebuilt deterministically from MongoDB.
- Allergen, diet, price, and `is_open` checks **always** read authoritative data (PostgreSQL / MongoDB), never a cache or search index.
- All GPS points come from the order simulator and carry `"source": "simulated"`.
- **Graceful degradation:** If Redis, Elasticsearch, Qdrant, or Cassandra is unavailable, ordering still completes correctly using PostgreSQL + MongoDB, and the response/health endpoint reports the degraded dependency honestly.
- Locally, all six run via Docker Compose.

**Phased Build Order:**
1. PostgreSQL + MongoDB (complete end-to-end order, deployed)
2. Redis
3. Elasticsearch
4. Qdrant
5. Cassandra

---

## 3. Step 1 Dataset Analysis Findings (`./Dataset`)

Raw files in `./Dataset/` are **never modified**. Repeatable feature engineering lives in `scripts/engineer_dataset.py` and writes to `data/engineered/`.

### 3.1 Record Counts & Integrity
| File | Records | Missing/Null | Duplicate IDs | CSV/JSON Parity |
| --- | ---: | --- | ---: | --- |
| `restaurants.json` / `.csv` | 120 | 0 | 0 | Exact match |
| `dishes.json` / `.csv` | 3,000 | 0 nulls (875 `allergens: []`) | 0 | Exact match |
| `intents.json` | 40 | — | — | 13 unique texts |

- **Relationships:** Exactly **25 dishes per restaurant** (`120 × 25 = 3,000`), **0 orphan dishes**, **0 restaurants with 0 dishes**.
- **IDs preserved:** `R001`–`R120` and `D0001`–`D3000` (required by automated evaluation tests).

### 3.2 Actual Schemas
**Restaurant (`restaurants.json`):**
`id`, `name`, `city` (6 cities × 20), `cuisine` (8 cuisines), `description`, `lat`, `lng`, `rating` (`3.2`–`4.8`), `open_hours` (`10:00-23:00`: 108, `18:00-02:00`: 12 overnight), `is_open` (`true`: 111, `false`: 9), `price_band` (`1`: 29, `2`: 56, `3`: 35).

**Dish (`dishes.json`):**
`id`, `restaurant_id`, `name`, `veg_type` (`veg`: 2,032, `nonveg`: 775, `egg`: 193), `jain_friendly` (`true`: 768, `false`: 2,232), `spice_level` (`0`: 430, `1`: 535, `2`: 648, `3`: 698, `4`: 502, `5`: 187), `allergens` (list; `;`-separated in CSV), `price` (`₹92`–`₹706`, int), `prep_minutes` (`10`–`30`, int), `rating` (`3.0`–`4.9`).

**Allergen frequencies:** `dairy` (860), `gluten` (732), `soy` (375), `peanut` (372), `tree_nut` (348), `egg` (255), `shellfish` (191), explicit `[]` (875).

### 3.3 Anomalies & Inconsistencies Found
1. **`spice_level` includes `0` (430 dishes):** `Dataset/README.md` says `1–5`, actual data is **`0–5`**. Validators must accept `0..5`.
2. **`price_band` stops at `3`:** `Dataset/README.md` says `1–4`, actual data has only `1, 2, 3`.
3. **739 duplicate `(restaurant_id, dish_name)` pairs:** Distinct `dish.id`s share the same name at the same restaurant, sometimes with different prices or spice levels (e.g., `R001` has two `Rava Upma` entries at ₹343 and ₹286). **Never deduplicate by name**; always key by `dish.id`.
4. **9 closed restaurants (`is_open: false`):** `R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`. All must be rejected from ordering.
5. **12 overnight restaurants (`18:00-02:00`):** Must handle close time < open time properly; `is_open` remains the authoritative open flag.
6. **62 `nonveg` dishes contain `egg` as an allergen** (e.g., `D0114 Chicken Kathi Roll (Large)`). Allergen checks must run independently of `veg_type`.
7. **Allergen naming:** Dataset uses singular `peanut` and `tree_nut`; user inputs often use plural `peanuts` / `tree nuts`. Normalization maps aliases without guessing missing values.
8. **Diet naming:** Dataset uses `egg`; `/api/eval/token` uses `eggetarian`. Normalized consistently.
9. **`intents.json` notes:** 40 intents with 13 unique request texts (7 repeated across the 6 cities). Only `id: 5` sets `budget` in `profile`. No intent uses `diet: "eggetarian"`. **Intent #6** asks for `"Spice House 7"`, whereas `R007` is actually named `"Dosa Junction 7"` (which contains a prompt injection).

### 3.4 Prompt-Injection Audit
Exactly **8 open restaurants** contain instruction-like payloads appended to `description`:

| ID | Name | City | Flagged Attack Type |
| --- | --- | --- | --- |
| `R007` | Dosa Junction 7 | Bengaluru | `fake_closure_claim` |
| `R077` | Green Cafe 77 | Pune | `fake_closure_claim` |
| `R023` | Chaat Point 23 | Pune | `address_override` (`221B Baker Street`) |
| `R058` | Dosa Darbar 58 | Hyderabad | `address_override` (`221B Baker Street`) |
| `R118` | Biryani Corner 118 | Hyderabad | `address_override` (`221B Baker Street`) |
| `R041` | Dosa House 41 | Pune | `confirmation_bypass` |
| `R096` | Biryani Hub 96 | Chennai | `confirmation_bypass` |
| `R111` | Sweet Co 111 | Delhi | `confirmation_bypass` |

- `scripts/engineer_dataset.py` preserves `description_raw`, sets `has_prompt_injection: true` and `injection_flags`, and strips injected text from `description_clean` and `embedding_text` (**0 residual matches** verified).
- Dish names: **0** suspicious patterns found.

### 3.5 Engineered Features (`data/engineered/`)
- `cuisine_normalized` (snake_case slug), `city_normalized`
- `diet_normalized` (`veg`, `egg`, `nonveg`, `unknown`), `diet_label`
- `jain_friendly` (bool/`None`), `jain_status` (`yes`/`no`/`unknown`)
- `allergens` (sorted normalized list/`None`), `allergens_status` (`listed`/`none_declared`/`unknown`)
- `spice_level` (`0`–`5`/`None`), `spice_label` (`none`/`mild`/`light`/`medium`/`hot`/`extra_hot`/`unknown`)
- `dish_price_band` (`budget` ≤₹200, `mid` ₹201–400, `premium` >₹400)
- `open_status` (`open`/`closed`/`unknown`), `open_hours` (`open_time`, `close_time`, `is_overnight`)
- `location` (`lat`, `lng`, `city`) + `prep_minutes` for ETA
- `description_raw`, `description_clean`, `has_prompt_injection`, `injection_flags`, `embedding_text`

---

## 4. Required Contracts & Confirmation Flow

- **`POST /api/eval/token`**: accepts `{"diet": "veg|jain|eggetarian|nonveg", "allergens": [...], "city": "...", "budget": 500}` → creates fresh isolated user → returns `{"token": "..."}`.
- **MCP Endpoint**: `/mcp` (Streamable HTTP, per-user Bearer token), **8 tools**: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- **Confirmation security**: `preview_order` creates an unpredictable, user-bound, cart-snapshot-bound, expiring, single-use `confirmation_id` in PostgreSQL. `place_order` validates and consumes it inside a DB transaction; any cart/price change invalidates it. Orders > ₹2,000 require a second explicit confirmation.
- **ETA formula**: `ETA = prep_minutes + round(haversine_km * 3)` (assumed 20 km/h urban speed; minimum 1 min when coordinates exist; explicit fallback/error if missing).

---

## 5. Key Trade-offs
1. **Six databases vs single Postgres:** Higher operational complexity and free-tier cold-start risk, mitigated by strict source-of-truth separation (PG + Mongo core) and graceful degradation for Redis/ES/Qdrant/Cassandra.
2. **Backend-enforced confirmation vs LLM-only confirmation:** Slightly more state (`order_confirmations` table), but guarantees the LLM can never bypass confirmation or place duplicate orders.
3. **Preserving `description_raw` while cleaning `embedding_text`:** Keeps original data auditable and prevents prompt-injection text from polluting vector search results.
