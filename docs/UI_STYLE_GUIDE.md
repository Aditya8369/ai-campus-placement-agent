# UI Style Guide

Conventions for building accessible, consistent, theme-aware templates in **AI Campus Placement Agent**.

## Themes (Light & Dark Mode)

- Use Bootstrap 5.3 theme-aware utilities (`bg-body`, `bg-body-tertiary`, `text-body`, `text-body-secondary`, `border-subtle`) instead of hardcoded `bg-white` or `text-dark` classes.
- Always test both light and dark modes (`[data-bs-theme="dark"]`) and maintain at least **4.5:1** text contrast (WCAG AA) for body text, buttons, badges, and placeholders.
- Load `static/js/theme_session.js` on every standalone page so user theme selection persists across navigation.

## Spacing & Bootstrap 5 Rules

- Use valid Bootstrap 5 spacing utilities (`0`, `1`, `2`, `3`, `4`, `5`, `auto`). Do **not** use Tailwind-style `.5` classes (`p-1.5`, `px-1.5`, `py-1.5`).
- Keep interactive touch targets at least `44px` tall on mobile (`min-height: 44px`).
- Avoid `display: inline-flex` on native `<select>` elements (Chromium breaks the dropdown arrow onto a second line).

## Accessibility

- Every page should include one semantic `<h1>` and a `<main id="main-content" tabindex="-1">` landmark.
- Inline form validation errors must use `role="alert"` and avoid blocking `window.alert()` dialogs.
- External `target="_blank"` links must include `rel="noopener noreferrer"`.
- Icon-only buttons and toggles must declare descriptive `aria-label` attributes (and `aria-pressed` for toggles).

## Branding

- Render `{{ branding.product_name }}` dynamically and include `_brand_head.html` so white-label branding tokens apply consistently.
- Standardize default `theme-color` meta tags to `#2563eb`.
