# DESIGN.md: Twiggy UI and interaction rules

Goal: an attractive, lively food-ordering product where every interaction does something real. It must not look like a generic AI template. Requirements and architecture are in `BRAIN.md`.

## 1. Signature idea: the live order ticket
The cart is a kitchen order ticket that fills in as the user chats. It shows items with steppers, fees, total, ETA, a budget bar, and safety lines ("No peanuts: checked", "Vegetarian: checked"). A safety line appears only when the backend has actually checked it. At preview, the same ticket becomes the confirmation card. Make this the most polished element and keep the rest quiet.

## 2. Visual system
| Token | Value | Use |
|---|---|---|
| canvas | `#F7F8F5` | page |
| surface | `#FFFFFF` | cards, ticket |
| ink | `#16241D` | text, dark header |
| brand | `#C2410C` | primary buttons, active states |
| highlight | `#FFC845` | selection, budget bar, with ink text |
| veg | `#18794E` | diet marker |
| nonveg | `#A61B1B` | diet marker |

- Fonts: Bricolage Grotesque for headings, Figtree for text, tabular numbers for prices.
- Type scale: 14, 16, 20, 28, 40px. Spacing steps of 4px.
- Radius: 6px for controls, 10px for cards. No pills.
- Depth: thin borders, one soft shadow for the ticket only.
- Diet markers use the Indian food symbol plus a text label, never color alone.
- Icons: Lucide only.

## 3. Layout
```
Desktop                                  Mobile
+------------------------------------+   +--------------+
| logo      orders      profile      |   | header       |
+--------------------+---------------+   | chat + cards |
| chat               | order ticket  |   |              |
|  dish cards        |  items        |   +--------------+
|  tool trace        |  budget bar   |   | cart bar     |
| [suggestions]      |  total, ETA   |   | input        |
| [input]            |  [Preview]    |   +--------------+
+--------------------+---------------+   Cart bar opens the ticket as a bottom sheet.
```
No horizontal page scrolling at 360px.

## 4. Interactions (build in this order)
1. **Streaming chat** with a stop button and retry on failure.
2. **Dish cards** in chat: name, restaurant, price, ETA, spice level, dataset rating, allergens, Add button that turns into a stepper.
3. **Order ticket** updates immediately after the server confirms; changed rows highlight briefly.
4. **Constraint chips** showing what Genie understood (veg, no peanuts, under ₹300, 30 min). Removable chips rerun the search. Profile diet and allergens are locked and can be changed only in Profile.
5. **Suggestion buttons** for the next step ("Make it two", "Less spicy", "Show menu").
6. **Tool trace**: one line per step ("Searching restaurants", "Checking allergens"), expandable for input and result summaries. No tokens or prompts.
7. **Confirmation**: preview ticket with "Place order" and "Change order", countdown to expiry. Above ₹2,000, a second confirmation step states the total.
8. **Tracking**: five-step progress bar driven by real order status.
9. **Blocked item**: say why ("Contains peanuts") and offer a safe alternative from real search results.
10. **Landing hero**: "Tell Genie what you feel like eating. It respects your diet, allergies and budget." with a working input and three example prompts.

Every button calls the real backend or sends a real chat message.

## 5. Motion
- 150 to 250ms, only in response to an action or a status change: add to cart, ticket update, sheet open, tracking step.
- Press and hover feedback on controls.
- No scroll animations, parallax or continuous floating. Respect reduced motion.

## 6. States
Every data view has loading (skeleton), empty (with a next action), error (what happened and how to fix it) and success. Success shows only after the server confirms. Disable buttons while a request is running.

## 7. Images and content
- Use images only if they are real or licensed and match the dish. Otherwise use a clean text tile colored by cuisine. Compress and add alt text.
- No invented reviews, ratings, discounts or metrics. No placeholder text, emoji icons, purple gradients, glassmorphism, "Made with AI" tag or heavy em dashes.

## 8. Pages
Landing, signup, login, profile, Genie (chat and cart), order preview, tracking, history, Privacy Policy, Terms, custom 404.

- Unique title and meta description per page, one favicon.
- Logo links home, emails are `mailto:`, no unused or broken links.
- Footer year is automatic.
- Privacy Policy describes real data use, including diet and allergy data and the LLM provider.
- Custom domain only if already owned.

## 9. Accessibility and check
Keyboard access, visible focus, labelled controls, readable contrast, 44px touch targets. Before saying done, check 360px and desktop widths, click every button and confirm the console has no errors.
