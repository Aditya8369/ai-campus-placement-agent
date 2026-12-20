# CSS Selector Usage & Hygiene Report — PASSED

- **Stylesheets scanned:** 6
- **Total CSS rule blocks:** 817
- **Total CSS selectors checked:** 1432
- **Unmatched selectors (un-allowlisted):** 0
- **Allowlisted dynamic/runtime/contract selectors:** 79
- **Syntax / brace balance errors:** 0
- **Empty rule blocks:** 0

## Unmatched Selectors Matching No Template or Script

None — all non-allowlisted CSS selectors match active templates, scripts, or HTML emitters.

## Allowlisted Dynamic, Utility & Test-Contract Selectors

| File | Line | Selector | Allowlist Justification |
|---|---:|---|---|
| `static/css/company_name_overflow.css` | 7 | `.company-name-cell` | .company-name-cell: Company name cell overflow protection hook in static/css/company_name_overflow.css |
| `static/css/company_name_overflow.css` | 7 | `.application-card-title` | .application-card-title: Long company/title overflow protection hook in static/css/company_name_overflow.css |
| `static/css/company_name_overflow.css` | 7 | `.company-badge-label` | .company-badge-label: Long company badge wrapping hook in static/css/company_name_overflow.css |
| `static/css/company_name_overflow.css` | 16 | `.company-name-truncate` | .company-name-truncate: Company name ellipsis truncation helper in static/css/company_name_overflow.css |
| `static/css/company_name_overflow.css` | 26 | `.application-card-header` | .application-card-header: Responsive company/card wrapping hook in static/css/company_name_overflow.css |
| `static/css/company_name_overflow.css` | 26 | `.company-header-row` | .company-header-row: Responsive company header row wrapping hook in static/css/company_name_overflow.css |
| `static/css/company_name_overflow.css` | 34 | `.application-card-header > *` | .application-card-header: Responsive company/card wrapping hook in static/css/company_name_overflow.css |
| `static/css/company_name_overflow.css` | 34 | `.company-header-row > *` | .company-header-row: Responsive company header row wrapping hook in static/css/company_name_overflow.css |
| `static/css/print.css` | 117 | `.table-dark` | .table-dark: Bootstrap table theme class overridden in @media print and asserted by tests/test_dashboard_print_pdf.py |
| `static/css/print.css` | 155 | `.drawer-mobile` | .drawer-mobile: Mobile drawer rule asserted by tests/test_mobile_responsiveness.py and tests/test_reduced_motion.py |
| `static/css/print.css` | 217 | `.fab-mobile` | .fab-mobile: Mobile floating action button rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/print.css` | 217 | `.tooltip` | .tooltip: Bootstrap 5 dynamically injected tooltip container hidden in print stylesheet |
| `static/css/print.css` | 217 | `.mobile-action-bar` | .mobile-action-bar: Mobile sticky action bar rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/print.css` | 410 | `.collapsing` | .collapsing: Bootstrap 5 runtime transition class added during collapse/accordion animations |
| `static/css/print.css` | 472 | `.chart-container` | .chart-container: Print layout container rule shared across dashboard print stylesheets |
| `static/css/reduced_motion.css` | 17 | `.pulse-indicator` | .pulse-indicator: Reduced-motion guard hook in static/css/reduced_motion.css |
| `static/css/reduced_motion.css` | 17 | `.skeleton-shimmer` | .skeleton-shimmer: Reduced-motion guard hook in static/css/reduced_motion.css |
| `static/css/style.css` | 407 | `.priority-high` | .priority-high: Dynamically assembled via Jinja `priority-{{ ... }}` in dashboard.html and JS template literals in script.js / modules/dashboard.js |
| `static/css/style.css` | 408 | `.priority-medium` | .priority-medium: Dynamically assembled via Jinja `priority-{{ ... }}` in dashboard.html and JS template literals in script.js / modules/dashboard.js |
| `static/css/style.css` | 409 | `.priority-low` | .priority-low: Dynamically assembled via Jinja `priority-{{ ... }}` in dashboard.html and JS template literals in script.js / modules/dashboard.js |
| `static/css/style.css` | 1064 | `.benchmark-card` | .benchmark-card: Responsive card spacing rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2175 | `.strength-bar-medium` | .strength-bar-medium: Selected dynamically during password strength metering in static/js/script.js and static/js/modules/auth.js |
| `static/css/style.css` | 2180 | `.strength-bar-strong` | .strength-bar-strong: Selected dynamically during password strength metering in static/js/script.js and static/js/modules/auth.js |
| `static/css/style.css` | 2190 | `.strength-badge-medium` | .strength-badge-medium: Selected dynamically during password strength metering in static/js/script.js and static/js/modules/auth.js |
| `static/css/style.css` | 2195 | `.strength-badge-strong` | .strength-badge-strong: Selected dynamically during password strength metering in static/js/script.js and static/js/modules/auth.js |
| `static/css/style.css` | 2225 | `.btn-toggle-password` | .btn-toggle-password: Password visibility toggle button styling asserted by tests/test_password_strength.py |
| `static/css/style.css` | 2232 | `.btn-toggle-password:hover` | .btn-toggle-password: Password visibility toggle button styling asserted by tests/test_password_strength.py |
| `static/css/style.css` | 2232 | `.btn-toggle-password:focus` | .btn-toggle-password: Password visibility toggle button styling asserted by tests/test_password_strength.py |
| `static/css/style.css` | 2249 | `[data-bs-theme="dark"] .btn-toggle-password` | .btn-toggle-password: Password visibility toggle button styling asserted by tests/test_password_strength.py |
| `static/css/style.css` | 2255 | `[data-bs-theme="dark"] .btn-toggle-password:hover` | .btn-toggle-password: Password visibility toggle button styling asserted by tests/test_password_strength.py |
| `static/css/style.css` | 2255 | `[data-bs-theme="dark"] .btn-toggle-password:focus` | .btn-toggle-password: Password visibility toggle button styling asserted by tests/test_password_strength.py |
| `static/css/style.css` | 2366 | `.badge-note-technical` | .badge-note-technical: Dynamically assembled via `badge-note-{{ note.category|lower|replace(' ', '-') }}` and JS in templates/notes.html |
| `static/css/style.css` | 2372 | `.badge-note-hr` | .badge-note-hr: Dynamically assembled via `badge-note-{{ note.category|lower|replace(' ', '-') }}` and JS in templates/notes.html |
| `static/css/style.css` | 2378 | `.badge-note-dsa` | .badge-note-dsa: Dynamically assembled via `badge-note-{{ note.category|lower|replace(' ', '-') }}` and JS in templates/notes.html |
| `static/css/style.css` | 2429 | `.stage-badge-applied` | .stage-badge-applied: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2435 | `.badge-note-company-preparation` | .badge-note-company-preparation: Dynamically assembled via `badge-note-{{ note.category|lower|replace(' ', '-') }}` and JS in templates/notes.html |
| `static/css/style.css` | 2441 | `[data-bs-theme="dark"] .badge-note-technical` | .badge-note-technical: Dynamically assembled via `badge-note-{{ note.category|lower|replace(' ', '-') }}` and JS in templates/notes.html |
| `static/css/style.css` | 2445 | `[data-bs-theme="dark"] .badge-note-hr` | .badge-note-hr: Dynamically assembled via `badge-note-{{ note.category|lower|replace(' ', '-') }}` and JS in templates/notes.html |
| `static/css/style.css` | 2449 | `[data-bs-theme="dark"] .badge-note-dsa` | .badge-note-dsa: Dynamically assembled via `badge-note-{{ note.category|lower|replace(' ', '-') }}` and JS in templates/notes.html |
| `static/css/style.css` | 2453 | `[data-bs-theme="dark"] .badge-note-company-preparation` | .badge-note-company-preparation: Dynamically assembled via `badge-note-{{ note.category|lower|replace(' ', '-') }}` and JS in templates/notes.html |
| `static/css/style.css` | 2457 | `.stage-badge-assessment` | .stage-badge-assessment: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2463 | `.stage-badge-interview` | .stage-badge-interview: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2469 | `.stage-badge-selected` | .stage-badge-selected: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2475 | `.stage-badge-rejected` | .stage-badge-rejected: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2481 | `[data-bs-theme="dark"] .stage-badge-applied` | .stage-badge-applied: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2485 | `[data-bs-theme="dark"] .stage-badge-assessment` | .stage-badge-assessment: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2489 | `[data-bs-theme="dark"] .stage-badge-interview` | .stage-badge-interview: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2493 | `[data-bs-theme="dark"] .stage-badge-selected` | .stage-badge-selected: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2497 | `[data-bs-theme="dark"] .stage-badge-rejected` | .stage-badge-rejected: Returned dynamically by stageBadgeClass() in templates/applications.html |
| `static/css/style.css` | 2657 | `.mobile-action-bar` | .mobile-action-bar: Mobile sticky action bar rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2680 | `.filter-pills-container` | .filter-pills-container: Mobile horizontal filter pills rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2689 | `.filter-pills-container::-webkit-scrollbar` | .filter-pills-container: Mobile horizontal filter pills rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2693 | `.filter-pills-container::-webkit-scrollbar-thumb` | .filter-pills-container: Mobile horizontal filter pills rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2721 | `.interview-question-box` | .interview-question-box: Mobile interview question card rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2735 | `.h1` | .h1: Bootstrap heading utility class styled for narrow mobile screens |
| `static/css/style.css` | 2753 | `.btn-mobile-full` | .btn-mobile-full: Mobile full-width button helper asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2759 | `.horizontal-chips-scroll` | .horizontal-chips-scroll: Mobile horizontal chips scroll helper asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2780 | `.drawer-mobile` | .drawer-mobile: Mobile drawer rule asserted by tests/test_mobile_responsiveness.py and tests/test_reduced_motion.py |
| `static/css/style.css` | 2793 | `.drawer-mobile.show` | .drawer-mobile: Mobile drawer rule asserted by tests/test_mobile_responsiveness.py and tests/test_reduced_motion.py |
| `static/css/style.css` | 2798 | `.fab-mobile` | .fab-mobile: Mobile floating action button rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2815 | `.fab-mobile:active` | .fab-mobile: Mobile floating action button rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2820 | `.code-editor-mobile-view` | .code-editor-mobile-view: Mobile code editor sizing rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2826 | `.sticky-bottom-submit` | .sticky-bottom-submit: Mobile sticky submit bar rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 2856 | `.hide-skill-highlights .resume-keyword-matched` | .hide-skill-highlights: Dynamically toggled via classList.toggle('hide-' + cat + '-highlights', ...) in static/js/script.js |
| `static/css/style.css` | 2856 | `.hide-number-highlights .resume-highlight-number` | .hide-number-highlights: Dynamically toggled via classList.toggle('hide-' + cat + '-highlights', ...) in static/js/script.js |
| `static/css/style.css` | 2856 | `.hide-verb-highlights .resume-highlight-verb` | .hide-verb-highlights: Dynamically toggled via classList.toggle('hide-' + cat + '-highlights', ...) in static/js/script.js |
| `static/css/style.css` | 3715 | `.home-navbar.navbar-expand-xxl .navbar-collapse.collapsing` | .collapsing: Bootstrap 5 runtime transition class added during collapse/accordion animations |
| `static/css/style.css` | 5020 | `.table-dark` | .table-dark: Bootstrap table theme class overridden in @media print and asserted by tests/test_dashboard_print_pdf.py |
| `static/css/style.css` | 5055 | `.drawer-mobile` | .drawer-mobile: Mobile drawer rule asserted by tests/test_mobile_responsiveness.py and tests/test_reduced_motion.py |
| `static/css/style.css` | 5119 | `.fab-mobile` | .fab-mobile: Mobile floating action button rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 5119 | `.tooltip` | .tooltip: Bootstrap 5 dynamically injected tooltip container hidden in print stylesheet |
| `static/css/style.css` | 5119 | `.mobile-action-bar` | .mobile-action-bar: Mobile sticky action bar rule asserted by tests/test_mobile_responsiveness.py |
| `static/css/style.css` | 5299 | `.collapsing` | .collapsing: Bootstrap 5 runtime transition class added during collapse/accordion animations |
| `static/css/style.css` | 5359 | `.chart-container` | .chart-container: Print layout container rule shared across dashboard print stylesheets |
| `static/css/style.css` | 5436 | `.recording-dot` | .recording-dot: Reduced-motion animation guard asserted by tests/test_reduced_motion.py |
| `static/css/style.css` | 5493 | `:root[data-reduced-motion="true"] .recording-dot` | .recording-dot: Reduced-motion animation guard asserted by tests/test_reduced_motion.py |
| `static/css/style.css` | 5493 | `html.reduced-motion .recording-dot` | .recording-dot: Reduced-motion animation guard asserted by tests/test_reduced_motion.py |
| `static/css/zoom_accessibility.css` | 8 | `.action-bar` | .action-bar: Reusable 200%-zoom flex-wrapping container helper in static/css/zoom_accessibility.css |
| `static/css/zoom_accessibility.css` | 8 | `.form-actions` | .form-actions: Reusable 200%-zoom flex-wrapping form actions helper in static/css/zoom_accessibility.css |
