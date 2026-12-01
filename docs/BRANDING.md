# White-Label College Branding Guide

Colleges and universities deploying the platform can customize the product name, logo, primary brand colour, and footer text across web templates and transactional emails via either a JSON settings file or environment variables.

## Configuration Options

| Setting Key (`branding.json`) | Environment Variable | Default | Validation & Behaviour |
|---|---|---|---|
| `product_name` | `BRAND_PRODUCT_NAME` (or `APP_BRAND_NAME`) | `AI Campus Placement Agent` | Trimmed string up to 80 characters; updates titles, navbar headers, and email sender/header text. |
| `short_name` | `BRAND_SHORT_NAME` | First 24 chars of `product_name` | Compact label used for mobile web app title metadata. |
| `logo_path` | `BRAND_LOGO_PATH` | `null` (renders default cap icon) | Must be a local image inside `static/` (e.g., `/static/icons/icon-192x192.png`) or an `https://` URL ending in `.png`, `.jpg`, `.jpeg`, `.svg`, `.webp`, or `.ico`. Invalid/missing paths log a warning and fall back to the default icon. |
| `primary_color` | `BRAND_PRIMARY_COLOR` (or `BRAND_PRIMARY_COLOUR`) | `#2563eb` | Accepts `#RGB` or `#RRGGBB` hex. Non-hex values fall back to `#2563eb` with a warning. Low-contrast colours (`< 4.5:1` against `#ffffff`) are darkened along the same hue until WCAG AA contrast (`>= 4.5:1`) is satisfied, with a logged warning. |
| `footer_text` | `BRAND_FOOTER_TEXT` | `© 2026 <product_name>...` | Custom footer copyright/credit line shown across web templates and notification emails (max 200 chars). |

## Precedence Rules

1. **Defaults** apply when no settings file or environment variable is provided.
2. **Settings File** (`BRANDING_CONFIG_PATH`, or auto-detected `branding.json` / `config/branding.json` in the project root) overrides defaults.
3. **Environment Variables** (`BRAND_*`) override values in the settings file so container and serverless deployments can customize branding cleanly without modifying tracked files.

## Quick Setup

### Option A: JSON Settings File

Copy the provided sample configuration file:

```bash
cp branding.example.json branding.json
```

Or specify a custom location:

```bash
export BRANDING_CONFIG_PATH=/etc/placement-portal/branding.json
```

### Option B: Environment Variables

```bash
export BRAND_PRODUCT_NAME="State Institute Career Portal"
export BRAND_LOGO_PATH="/static/icons/icon-192x192.png"
export BRAND_PRIMARY_COLOR="#0f766e"
export BRAND_FOOTER_TEXT="© 2026 State Institute Placement Cell"
```

## Contrast & Accessibility Safeguards

- All configured primary colours are tested against white (`#ffffff`) using WCAG 2.1 relative luminance.
- Colours below **4.5:1** contrast (such as bright yellow `#facc15` or pastel blue `#93c5fd`) are automatically darkened to the closest accessible shade preserving hue, or rejected to the safe default when strict mode is requested.
- Both adjusted hex (`primary_color`), darker gradient stop (`primary_dark`), and contrast ratio metadata are exposed to templates and emails via the `branding` context object and CSS variables (`--primary-blue`, `--primary-dark`, `--bs-primary`).
