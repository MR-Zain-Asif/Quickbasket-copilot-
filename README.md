<div align="center">

<!-- Animated Waving Hero Banner -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:FF5A1F,45:16A34A,100:0F172A&height=230&section=header&text=QuickBasket%20AI%20Copilot&fontSize=48&fontColor=FFFFFF&animation=twinkling&fontAlignY=36&desc=Karachi%20Online%20Grocery%20Store%20-%20Customer%2C%20Staff%20and%20CEO%20Suite&descAlignY=58&descSize=16" width="100%" alt="QuickBasket Banner" />

<!-- Animated Typing Tagline -->
<a href="https://quickbasket-copilot.vercel.app">
  <img src="https://readme-typing-svg.demolab.com?font=Inter&weight=700&size=21&duration=2400&pause=700&color=FF5A1F&center=true&vCenter=true&width=720&lines=15-Min+Express+Grocery+Delivery+Across+Karachi;Dual+AI+Copilots%3A+Customer+Shopping+%2B+Staff+Operations;Live+Supabase+Auth%2C+Stock-Limited+Cart+and+Checkout;Instant+Prompt-Injection+and+Off-Topic+Guardrails;Per-Tab+Multi-Role+Sessions+(Customer+%7C+Staff+%7C+CEO);73+Offline+Pytest+Tests+Passing+Zero-Internet" alt="QuickBasket Typing" />
</a>

<br/><br/>

<!-- Live Demo + Tech Badges -->
[![Live Demo](https://img.shields.io/badge/Live%20Demo-quickbasket--copilot.vercel.app-FF5A1F?style=for-the-badge&logo=vercel&logoColor=white)](https://quickbasket-copilot.vercel.app)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1.x-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-Ultra%20Fast%20LLM-FF5A1F?style=for-the-badge)
![Supabase](https://img.shields.io/badge/Supabase-Auth%20%26%20Postgres-16A34A?style=for-the-badge&logo=supabase&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-73%20Passed-16A34A?style=for-the-badge&logo=pytest&logoColor=white)

<br/><br/>

**Live App:** [https://quickbasket-copilot.vercel.app](https://quickbasket-copilot.vercel.app) &nbsp;|&nbsp;
**Customer Store:** [`/customer`](https://quickbasket-copilot.vercel.app/customer) &nbsp;|&nbsp;
**Staff Portal:** [`/staff`](https://quickbasket-copilot.vercel.app/staff) &nbsp;|&nbsp;
**CEO Admin:** [`/admin`](https://quickbasket-copilot.vercel.app/admin)

<br/>

<!-- Animated Divider -->
<img src="https://user-images.githubusercontent.com/73097560/115834477-dbab4500-a447-11eb-908a-139a6edaec5c.gif" width="100%" alt="divider" />

</div>

## Overview

**QuickBasket AI Copilot** is a production-ready, full-stack **online grocery & operations platform** built for **Karachi, Pakistan** — deployed live at **[quickbasket-copilot.vercel.app](https://quickbasket-copilot.vercel.app)**.  
It combines a **real e-commerce grocery storefront**, **real-time Supabase inventory & authentication**, **two specialized LangChain 1.x AI Copilots** (one for Customers, one for Staff), and an **Executive CEO Command Center** — all protected by deterministic Python guardrails and audited via JSON Lines logs.

### Why QuickBasket?
- **Zero-Trust AI Guardrails:** Prompt injections, jailbreaks, zero-width obfuscation, and off-topic questions (e.g. `"What is Python?"`) are blocked in **<1ms in Python** before ever reaching the LLM.
- **Real Stock-Enforced Commerce:** Every cart addition and checkout validates live `products.stock` in Supabase Postgres so customers can never over-order out-of-stock items.
- **Dual AI Copilots:**
  - **Customer Copilot** streams replies live (ChatGPT/Gemini style), opens an interactive **Quantity-Picker Modal** when quantities are omitted, adds multiple items in one call, and auto-redirects to **My Cart**.
  - **Staff Operations Copilot** (`copilot/staff_agent.py`) lets staff manage inventory, send restock orders to the CEO by product name + quantity (e.g. `"blender, 120"`), refill arrived stock, and advance order statuses (`placed` → `packed` → `out_for_delivery` → `delivered`).
- **Per-Tab Session Isolation:** Uses `sessionStorage` so you can run **Customer**, **Staff**, and **CEO Admin** simultaneously in separate browser tabs.

---

## System Architecture

```mermaid
flowchart TB
    Browser["Browser (Animated Auth Gate - Per-Tab sessionStorage)"] --> Router{"Role-Based Router"}
    Router -->|role = customer| CustUI["/customer — Grocery Storefront + Cart + Tracker + AI Copilot"]
    Router -->|role = staff| StaffUI["/staff — Staff Operations Hub + Staff AI Copilot"]
    Router -->|role = admin| AdminUI["/admin — CEO Executive Command Center"]

    CustUI --> CustGuard["Input + Off-Topic + PII + Canary Guardrails"]
    StaffUI --> StaffGuard["Staff Guardrails (copilot/staff_agent.py)"]

    CustGuard --> FastAPI["FastAPI Backend (copilot/api.py)"]
    StaffGuard --> FastAPI
    AdminUI --> FastAPI

    FastAPI --> LLM["Groq LLM (openai/gpt-oss-20b via LangChain 1.x)"]
    FastAPI --> Supa["Supabase Auth & Postgres (Connection Pooled + TTL Cache)"]
    FastAPI --> Logs["Masked Audit Logs (logs/copilot.jsonl)"]
```

---

## Role-Based Portals & Features

<table>
<tr>
<td width="33%" valign="top">

### Customer Store (`/customer`)
- **Animated Login & Sign Up** with floating mint/coral gradient orbs
- **Real Grocery Storefront** with category aisles (`Fresh`, `Grocery`, `Household`, `Electronics`) & live stock badges
- **Stock-Limited Cart & Checkout** with `- 1 +` steppers & flat **Rs 100** delivery fee
- **Streaming AI Copilot** (`/chat/stream`) with thinking dots, **Quantity-Picker Pop-up**, & 5s auto-redirect to Cart
- **Visual 4-Step Order Tracker** & **Refund Request** by product name
- **Refund Approved Pop-up** notification when CEO approves a refund

</td>
<td width="33%" valign="top">

### Staff Operations (`/staff`)
- **Dedicated Staff AI Copilot** (`copilot/staff_agent.py`) with separate memory & tools
- **Natural-Language Restocking** — say `"blender, 120"` to send a restock request to the CEO without knowing SKUs
- **Out-of-Stock Checkboxes** — tick unavailable items & transfer list to CEO
- **Incoming Stock & History** — 1-click **Refill Stock** when CEO approves shipment + full restock history
- **Customer Orders Control** — update orders `placed` → `packed` → `out_for_delivery` → `delivered`

</td>
<td width="33%" valign="top">

### CEO Admin Panel (`/admin`)
- **Live Executive KPIs** — Total Revenue, Total Orders, Staff Count, Out-of-Stock Alerts
- **Create Staff Logins Directly** — set Staff Name, Email & Password in 1 click
- **Promote Existing Users** — search signed-up users & assign `Staff` or `Customer`
- **Add New Products** directly to store inventory
- **Approve Staff Restocks** (`Order Stock`)
- **Customer Refund Reviews** — inspect order/delivery dates & Approve/Reject refunds

</td>
</tr>
</table>

---

## Brand Color Palette

| Role | Color Name | Hex | Used For |
|---|---|---|---|
| Primary | **Electric Leaf Green** | `#16A34A` | `"Basket"` logo mark, Add to Cart, active tabs |
| Secondary | **Speedy Coral Orange** | `#FF5A1F` | `"Quick"` logo mark, `15-Min Express` badges, cart pill |
| Highlight | **Crisp Mint Tint** | `#F0FDF4` | Fresh badges, checkout summary, highlights |
| Surface | **Clean Cloud White** | `#FFFFFF` | Product cards & main UI panels |
| Text | **Deep Obsidian** | `#0F172A` | Headings, prices, promo strip & CEO header |

---

## Security & Guardrails

| Layer | Protection | Implementation |
|---|---|---|
| **Input Guardrail** | Blocks empty, >1000 chars, 21+ jailbreak phrases, delimiter tags, zero-width tricks | `check_input()` in `copilot/safety.py` |
| **Off-Topic Shield** | Instant pre-LLM block for coding, math, trivia, and non-QuickBasket queries | `is_off_topic()` in `copilot/safety.py` |
| **PII Redaction** | Masks Pakistani phone numbers, CNICs, emails & card numbers in logs and prompts | `mask_pii()` + `PIIMiddleware` |
| **Canary Leak Guard** | Blocks any response containing `QB-SECRET-7731` (case-insensitive) | `output_guardrail` in `agent.py` & `staff_agent.py` |
| **HTTP Security** | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, Rate Limiting | Middleware in `copilot/api.py` |
| **Role Access Control** | Enforces Bearer token + `staff`/`admin` role checks (`401`/`403`) | `_require_user`, `_require_staff`, `_require_admin` |

---

## Key API Endpoints

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| `POST` | `/auth/signup`, `/auth/login` | Public | Supabase Auth & role resolution |
| `GET` | `/auth/me` | Auth | Verify session & user role |
| `GET` | `/store/products` | Public | Search & filter live Supabase catalog |
| `GET / POST / PATCH / DELETE` | `/cart`, `/cart/add`, `/cart/item` | Customer | Stock-enforced cart operations |
| `POST` | `/checkout` | Customer | Create order, decrement stock, clear cart |
| `POST` | `/chat`, `/chat/stream` | Customer | Streaming AI Shopping & Support Copilot |
| `POST` | `/refund-request`, `GET /my-refunds` | Customer | Rule-checked refunds & approval pop-up |
| `POST` | `/staff/chat` | Staff/Admin | Dedicated Staff Operations AI Copilot |
| `GET / PATCH` | `/staff/orders`, `/staff/orders/{id}/status` | Staff/Admin | Advance customer order lifecycle |
| `GET / POST` | `/restock-requests`, `/restock-requests/{id}/refill` | Staff/Admin | Staff restock requests & inventory refill |
| `GET / POST` | `/admin/stats`, `/admin/staff/create`, `/admin/products`, `/admin/refunds` | Admin (CEO) | CEO KPIs, staff creation, product & refund management |

---

## Project Structure

```text
├── copilot/
│   ├── agent.py          # Customer LangChain 1.x agent + shopping tools + guardrails
│   ├── staff_agent.py    # Dedicated Staff Operations LangChain agent + guardrails
│   ├── api.py            # FastAPI backend (/customer, /staff, /admin, /chat/stream)
│   ├── config.py         # Model factory (Groq / Google Gemini) & env config
│   ├── supabase_db.py    # Supabase Auth & PostgREST client (keep-alive + TTL cache)
│   ├── safety.py         # Input, off-topic, PII & canary guardrails
│   ├── store.py          # Deterministic QuickBasket refund & order rules
│   ├── logs.py           # Masked JSON Lines audit logging
│   └── cli.py            # CLI chat & log summary
├── frontend/
│   └── index.html        # Auth Gate, Customer Store, Staff Portal & CEO Admin UI
├── data/                 # Reference store catalog, orders & policies
├── specs/                # Feature specs, plans & tasks (01 through 10)
├── tests/                # 73 offline pytest tests (FakeChatModel & FakeSupabaseDB)
├── vercel.json           # Vercel serverless deployment config
└── pyproject.toml        # uv project & dependencies
```

---

## Quick Start (Local)

```bash
# 1. Install dependencies
uv sync

# 2. Configure environment variables
cp .env.example .env
# Fill in GROQ_API_KEY, SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, SUPABASE_SECRET_KEY, ADMIN_EMAIL

# 3. Run full offline test suite (73 tests, no internet needed)
uv run pytest -q

# 4. Start the FastAPI server
uv run uvicorn copilot.api:app --reload
```

Open **`http://127.0.0.1:8000`** in your browser.

---

<div align="center">

<img src="https://user-images.githubusercontent.com/73097560/115834477-dbab4500-a447-11eb-908a-139a6edaec5c.gif" width="100%" alt="divider" />

<!-- Animated Footer Wave -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0F172A,50:16A34A,100:FF5A1F&height=120&section=footer&text=Built%20for%20Karachi%20-%20Powered%20by%20LangChain%20and%20Supabase&fontSize=16&fontColor=FFFFFF&fontAlignY=70" width="100%" alt="QuickBasket Footer" />

</div>

### Database migrations and response timing

Apply `migrations/001_checkout.sql` and `migrations/002_portal_records.sql` to the target Supabase project before deploying this backend. Checkout calls a service-role RPC that writes the order, order lines, stock and cart in one transaction. The second migration copies existing refund and restock records from `staff_keys` when that table exists. Schedule the migration and backend rollout together so the old backend cannot write to the legacy table after the copy.

The JSON Lines audit log includes `chat_timing` events with the route and elapsed milliseconds. Compare warm and cold requests separately. The model limiter admits requests immediately while the rolling minute has available capacity. At the default quota, a seventh model call in a minute waits for the oldest call to expire. Each backend process has its own limiter.

For durable chat and pending approvals, also apply `migrations/003_conversations.sql` and set the server-side `CHECKPOINT_DATABASE_URL` to a direct or session-pooled PostgreSQL connection. The connection role needs ownership of the private schema or permissions to create and update its tables. Start the service once to initialize the LangGraph tables before adding workers. Without this setting the API uses process-local conversation storage.
