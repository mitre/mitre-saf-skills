# UI-Surface Verification — Gates 9, 12, 13 detail

The `ui`-scoped gates' full mechanics. SKILL.md holds the rule and the check;
this file holds the workflow. Applies only when the card's resolved surface is
`ui` (see `surface-modes.md`).

## Gate 9 — Browser live validation

If a browser-automation tool (Playwright MCP or equivalent) is installed,
**every UI change MUST be verified in the browser** before declaring done.
Unit tests verify code correctness — browser verification verifies feature
correctness. They are not interchangeable.

**When to run:** After Green + Gates 1-8, for ANY change that touches:
- UI component files (`.vue`, `.jsx`, `.tsx`, etc.)
- Server-rendered templates (HAML, ERB, Jinja, Blade, etc.)
- CSS/SCSS
- JavaScript that affects rendering

**What to verify:**
1. **Navigate** to the affected page (log in if needed)
2. **Golden path** — does the feature work as intended?
3. **Edge cases** — empty states, boundary conditions, role-gated elements
4. **No regressions** — do adjacent features still render correctly?
5. **Existing patterns** — does the implementation match how the rest of the app
   does the same thing? (the project's existing shared abstraction — mixin,
   composable, or equivalent — not manual HTTP calls)

**Before implementing ANY shared component integration:**
- READ how existing consumers use it (grep for imports, read their handlers)
- MATCH the established pattern exactly (mixins, prop shapes, event contracts)
- Do NOT write manual code when a mixin/composable/shared helper already handles it

**Anti-pattern that spawned this gate:** `gate-incidents.md#gate-9`.

**If browser automation is NOT available:** State explicitly "browser automation
not available — manual browser verification needed" and do NOT claim the
feature is verified.

## Gate 12 — Design system compliance

Before writing ANY CSS or modifying ANY UI component, check if the project has
an established design system. If it does, USE IT. Do not invent new patterns
when the system already provides them.

**Required checks:**
1. Does the project have CSS custom properties / design tokens? → Use project
   design tokens, not hardcoded colors
2. Does the project have a shared layout component? → Use it, not ad-hoc grid
   markup
3. Does the project have global component defaults? → Don't set per-instance
   props the global config already handles
4. Does the project have scoped style conventions? → No raw framework vars —
   use the project's design-system tokens

**Where to find the design system:** the project's design-system docs, the root
stylesheet's `:root` token block, and the global component config — or the
equivalent in the project at hand; the rule is "use the established token
vocabulary," not any specific path.

## Gate 13 — Visual verification workflow

**If the card touches ANY visual output — UI components, server-rendered
templates, CSS/SCSS, JavaScript that affects rendering — you MUST take a
browser screenshot and LOOK AT IT before closing the card.** Not "tests pass."
Not "build clean." You must SEE the result with your eyes.

**The workflow:**
1. Build the assets (`yarn build`, `npm run build`, `vite build`, or the
   project's equivalent)
2. Navigate to the affected page in the browser
3. Screenshot in dark mode AND light mode (or the project's theme pair)
4. READ the screenshot (not just take it — actually look at it)
5. If anything looks wrong — padding off, colors wrong, alignment broken —
   FIX IT before closing
6. Only THEN close the card

**Why this exists:** `gate-incidents.md#gate-13`.

**What counts as visual output:**
- Any UI component file change (template or style block)
- Any `.scss` / `.css` change
- Any server-rendered template change
- Any JavaScript that changes what renders (v-if logic, class bindings, style
  bindings)
- Any config change that affects rendering (global component config, theme
  settings)

**What does NOT require screenshots:**
- Pure backend changes (models, controllers, services) with no view changes
- Test-only changes
- Documentation changes (but DO verify docs build)
- API-only changes
