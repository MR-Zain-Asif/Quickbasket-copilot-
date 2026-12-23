# Plan: Animated White UI & New Logo

- Spec: specs/11-animated-white-ui/spec.md

## Approach
- Only `frontend/index.html` changes (CSS + small vanilla JS helpers). No backend change, no new package.
- Logo: an inline SVG mark (green gradient squircle, white basket whose handle forms a "Q", orange leaf tail). A small JS helper `qbLogo(size, animated)` renders it into every `.qb-logo` slot. Favicon uses the same SVG as a data URI.
- Theme: CSS variables for a white/green/orange palette, soft aurora blobs, glass header.
- Auth: split layout (animated brand side + glass form card), sliding tab indicator, name field expand/collapse, button shimmer + ripple, shake on error, spotlight that follows the cursor.
- Store: staggered card entrance keyed on search+category (`lastGridKey`), hover lift, fly-to-cart dot + cart pill bump, animated store hero banner.
- Staff/Admin: white headers with animated gradient border, panel cards glide in on panel switch, KPI count-up only when a value changes.
- Global: splash on first load, toast/modal/chat-bubble transitions, `@media (prefers-reduced-motion: reduce)` kill switch.

## Tests
- `tests/test_ui_motion.py` reads the served `/` HTML and checks each UI-A criterion marker (logo id, favicon, tab indicator, shake, grid key, KPI count-up, reduced-motion, sanitize still present).
