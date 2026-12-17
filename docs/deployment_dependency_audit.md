# Deployment dependency management

Canonical backend manifest: pyproject.toml. Frontend manifest: frontend/package.json.
The dependency-only main workflow resolves npm and Python 3.12 Linux constraints separately from the six-job application release gate. See locks/README.md for target scope and installation behavior. Docker, Render and CI use scripts/install_dependencies.py; local development uses the same script. The resolver commits only generated dependency files when main still matches its source revision. A failed resolution does not fabricate or commit partial locks.

Production requires HTTPS identity configuration and verified database TLS. Compose uses a dedicated local testing database. Existing migration guards remain unchanged; do not run isolated migration/import tools on production.

Status: dependency infrastructure committed; actual registry resolution and installed dependency audits not verified in the editing runtime. Full acceptance is M43. Historical reports are retained in Git history.
