# Dependency constraints

The dependency-only GitHub workflow resolves these files from the canonical pyproject.toml:
- production.txt: core and AI extras
- development.txt: core, AI and development extras
- semantic.txt: core, AI, development and optional offline semantic extras

The resolution target is Linux x86-64 and Python 3.12. These are exact transitive version constraints, not a cross-platform or hash-certified package archive. Other platforms use the bounded manifest; resolve their own constraints if needed. The installer uses the matching constraints when present. Missing files produce an explicit warning and a manifest-only installation, so existing deployment environments remain compatible until the resolver commits the files. Never describe that fallback as reproducible.

No tests or audits run in the resolver. The six-job foundation workflow remains the release acceptance gate. A generated lockfile is not evidence of successful builds or vulnerability checks.

## Independent resolution and recovery
Run `python scripts/resolve_dependencies.py frontend` with Node 22/npm, or `python scripts/resolve_dependencies.py production` (also `development` and `semantic`) with uv installed. The script stages output before replacing an existing lock. The GitHub workflow resolves each profile independently, retains successful artifacts and commits only successful outputs against an unchanged main. An optional semantic resolution failure no longer discards a valid frontend or production lock. Missing locks remain release blockers; manifest-only installation is not release reproducibility.

The four lockfiles are present on main as of d7da049. Release CI and Render pass --require-lock, and frontend CI uses npm ci without unlocked fallback. Local unsupported targets retain the explicitly labelled manifest-only fallback. Installation compatibility and dependency security remain acceptance tasks.
