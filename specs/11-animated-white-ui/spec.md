# Spec: Animated White UI & New Logo

- Feature: 11 Animated White UI (Bonus, frontend only)
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Give QuickBasket a new brand logo and a bright white theme with rich, smooth motion on the Login / Sign Up screen, the customer Store, the Staff Portal and the CEO Admin Panel. Look and feel only: no business rule, guardrail, log or approval step changes.

## 2. User stories
- As a customer, I want a memorable logo and a lively, animated Login / Sign Up screen so the store feels modern and trustworthy.
- As a customer, I want the store, cart, orders and copilot to feel smooth (cards that glide in, hover lift, add-to-cart feedback).
- As Staff and the CEO, I want the same white animated look in my portal, with KPIs that count up and panels that glide in.

## 3. Rules
- White theme everywhere (no dark hero cards in Staff or Admin).
- One logo used everywhere (auth screen, header, splash, browser tab icon).
- Motion must respect the user's "reduce motion" system setting.
- Live 5-second background refresh must not replay entrance animations.
- Markdown is still sanitized; guardrails, logs and staff approval are untouched.
- No new packages or external fonts/CDNs.

## 4. Acceptance criteria
- **UI-A1:** The page shows the new QuickBasket logo mark (auth, header, splash) and a matching favicon.
- **UI-A2:** Login / Sign Up has an animated background, a sliding tab indicator, animated field transitions and an error shake.
- **UI-A3:** Store product cards animate in (only on a new search/category, not on live refresh), lift on hover, and adding to cart shows a fly-to-cart effect.
- **UI-A4:** Staff and Admin headers use the white theme with animated accents; Admin KPIs count up when their value changes.
- **UI-A5:** A `prefers-reduced-motion` rule turns animations off.
- **UI-A6:** Existing safety in the page stays (DOMPurify sanitize, `aria-live`, no API keys in the HTML).

## 5. Edge cases
- Reduced-motion users see the same UI with no motion.
- Mobile (380px) has no horizontal overflow from decorative layers.

## 6. Change log
- v1 (2026-12-23): first version
