# Instructions for coding agents

Follow [Core Development & Safety Rules](DEVELOPMENT_RULES.md) for all changes in this repository.

Before editing, inspect relevant existing code and describe the intended effect, dependencies, permissions, system changes, and potential failure modes. Prefer minimal, reversible changes.

Do not silently introduce privileged execution, network access, persistence, new dependencies, destructive commands, telemetry, or changes to installation/startup behavior. Flag such work for explicit review and document it.

Verify changes with appropriate tests and report **what was actually tested**, what was not tested, and any remaining risk. Do not equate successful execution with verified safety or compatibility.

Before release, work through the checklist in DEVELOPMENT_RULES.md and report outstanding items. These instructions are a review standard, not a claim that the current codebase is already compliant.
