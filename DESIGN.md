# DESIGN.md: Twiggy UI and interaction rules

Goal: a vibrant, expressive food-ordering product styled to match the developer's portfolio (`https://johnsaida-shaik.vercel.app`), where every interaction does something real. Requirements and architecture are in `BRAIN.md`.

*(Updated per explicit project override: replaces the earlier flat `#F7F8F5` palette, gradient ban, and sharp-corner/no-pill rules with the portfolio theme tokens below.)*

## 1. Theme Tokens (Single Source of Truth)
All colors come exclusively from CSS custom properties on `:root` (light) and `[data-theme="dark"]` (dark). **No hardcoded hex codes inside components or other CSS rules.** Every background uses its own paired foreground color — never `--ink` as a background with fixed white text.

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--bg` | `#f6f4ff` | `#100e2a` | Page canvas |
| `--card` | `#ffffff` | `#1a1740` | Cards, Order Ticket, chat bubbles |
| `--surface-alt` | `#eeeaff` | `#242054` | Subtle inset surfaces, user bubble, locked chips |
| `--ink` | `#17143a` | `#f1eeff` | Primary readable text |
| `--muted` | `#5d5a82` | `#a9a5d6` | Secondary text |
| `--line` | `#ddd8f7` | `#2e2a63` | Borders and dividers |
| `--primary` | `#6d4aff` | `#9d88ff` | Primary buttons, links, active controls |
| `--on-primary` | `#ffffff` | `#100e2a` | Text on `--primary` |
| `--accent` | `#e0376f` | `#ff7aa5` | Gradient accent, borders, highlights |
| `--accent-ink` | `#b51f52` | `#ff7aa5` | Accessible accent text (>= 4.5:1) |
| `--success-bg` / `--success-ink` | `#e6f6ee` / `#0f5132` | `#11352b` / `#7ee7b8` | Verified safety lines, success alerts |
| `--error-bg` / `--error-ink` | `#fdecef` / `#8f1d35` | `#3b1726` / `#ff9cb5` | Errors, blocked items |
| `--warning-bg` / `--warning-ink` | `#fff5e0` / `#7a4600` | `#382810` / `#ffd17a` | High-value / budget notices |
| `--veg` / `--veg-bg` | `#0f6b43` / `#e6f6ee` | `#6ee7b7` / `#11352b` | Vegetarian & Jain marker |
| `--nonveg` / `--nonveg-bg` | `#9f1b32` / `#fdecef` | `#ff9cb5` / `#3b1726` | Non-veg marker |
| `--egg` / `--egg-bg` | `#8a4b00` / `#fff5e0` | `#ffd17a` / `#382810` | Eggetarian marker |

## 2. Typography & Geometry
- **Fonts:** `Bricolage Grotesque` for headings, `Figtree` for body text, `tabular-nums` for prices and metrics.
- **Buttons & chips:** pill-shaped (`border-radius: 999px`), minimum `44px` touch targets on main actions.
- **Cards & ticket:** rounded (`border-radius: 18px`), thin `--line` border, subtle shadow on Order Ticket and hovered cards.
- **Headline:** large gradient text (`linear-gradient(110deg, var(--primary), var(--accent))`).
- **Icons:** Lucide only — no emoji icons.
- **Diet markers:** Indian square-dot symbol **plus** text label, never color alone.

## 3. Theme Toggle
- Sun/Moon button in the header on every page.
- Sets `data-theme="light" | "dark"` on `<html>`.
- Persists choice in `localStorage` (`twiggy_theme`); defaults to `prefers-color-scheme`.
- Inline `<head>` script applies theme **before first paint** so there is zero flash on load.

## 4. Signature Interactions
1. **Hero canvas:** subtle cursor-reactive constellation/glow background (calm and non-jittery) with clickable cuisine/dish pill tags anchored cleanly to fill the Genie prompt, animated gradient headline, and typed example requests.
2. **Count-up stats:** strictly real numbers (`120` restaurants, `3,000` dishes, `6` cities).
3. **Dish cards:** subtle 3D tilt with cursor spotlight, Add button turning into a stepper, filter chips for cuisine, diet, and spice.
4. **Order ticket:** items slide in, budget bar animates, confirmation card flips open with expiry countdown, 5-step tracking bar fills as status advances.
5. **Chat:** typing indicator, expandable live tool trace, suggestion pills, shimmer skeleton loaders, Stop + Retry.
6. **Mobile:** sticky bottom cart bar opening Order Ticket as a slide-up sheet; zero horizontal scroll at `360px`.

## 5. Accessibility & Quality Bar
- Minimum **4.5:1** WCAG contrast on every text/background pair in both light and dark themes.
- Respect `prefers-reduced-motion` across all canvas and CSS animations.
- Unique title/meta description per page, favicon, Privacy Policy, Terms, custom 404, real contact link, automatic footer year.
- No fake data, invented reviews, or unverified metrics.
