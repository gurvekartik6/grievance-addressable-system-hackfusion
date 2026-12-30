# JanSahayak CSS architecture

The root layout loads six ordered global bundles. Their order is intentional: later bundles contain role/workspace refinements and must remain later in the cascade.

| Bundle | Consolidated source files | Responsibility |
| --- | --- | --- |
| `design-foundation.css` | `style.css`, `responsive.css`, `service-design.css`, `experience.css`, `control-density.css` | Base tokens, typography, public site foundation, shared controls and responsive primitives |
| `workspace-components.css` | `workspace-final.css`, `staff-desk.css`, `insights.css`, `m45.css`, `refinement.css` | Shared workspace components, staff desk, insights and refinements |
| `civic-components.css` | `civic.css`, `premium-system.css`, `workspace-architecture.css` | Civic visual components and workspace structure |
| `workspace-pages.css` | `signature-experience.css`, `workspace-experience.css`, `citizen-portal.css`, `workspace-hardening.css`, `workspace-quality.css` | Final workspace/page-specific behavior, citizen portal and shared theme/responsive quality layer |
| `workspace-shell-polish.css` | — | Final workspace shell, navigation and case-layout refinements |
| `visual-refresh.css` | — | Shared light/dark theme tokens and final public/workspace shell styling |

Source sections are marked inside each bundle. The original source order is preserved to avoid changing cascade behavior during consolidation.

## Separate stylesheets intentionally retained

- `app/site-location.module.css`: CSS module scoped to the site-location component.
- `public/pwa/offline.css`: separately loaded offline/PWA document stylesheet.

## Theme contract

The preferences UI sets `html[data-service-theme="light|dark"]`. Final shared colors are declared as `--civic-*` tokens in `visual-refresh.css` and mapped to the existing `--service-*` and `--jq-*` contracts. Prefer those tokens over role-specific hard-coded foreground/background pairs.

## Duplicate-selector policy

A selector can appear more than once when a later section intentionally refines an earlier component or breakpoint. Exact duplicate rules (same selector, declarations and at-rule context) were removed during consolidation. Differing declarations are retained where they represent cascade overrides; do not delete them without checking their rendered effect at desktop and mobile breakpoints.
