# Core Development & Safety Rules

These rules apply to **all software we create with AI assistance**, not only QuantumBridge. They are the minimum engineering standard for new features, bug fixes, integrations, installers, automations, and releases.

AI assistance is a development method, **not** evidence that code is correct, safe, or ready to publish.

## The 11 core rules

1. **Understand before implementing.** Explain any significant behavior, especially filesystem, process, network, hardware, permission, and configuration operations. Review generated code instead of accepting it on faith.
2. **Least privilege.** Use the minimum permissions and system access needed. Do not require administrator/root privileges without a justified, documented reason.
3. **Reversible changes.** Prefer changes that can be undone. Before altering an existing configuration or data file, identify the consequences, preserve it when appropriate, and provide recovery instructions.
4. **Verify dependencies and scripts.** Inspect package sources, versions, licenses, installation commands, third-party scripts, and supply-chain exposure. Avoid dependencies that offer little value.
5. **Fail safely.** Anticipate malformed input, missing devices, lost connectivity, partial installations, interrupts, and unavailable services. Do not leave the system in an unsafe or unexplained state.
6. **Transparent diagnostics.** Provide meaningful logs and, where practical, read-only checks that reveal what the program detects and intends to change. Do not expose credentials or sensitive data in logs.
7. **Honest testing and documentation.** Separate verified behavior from assumptions, experiments, and untested environments. State tested hardware/software versions and known limitations.
8. **No hidden modifications.** Document persistent services, autostart entries, scheduled tasks, modified permissions, network access, configuration writes, and uninstall leftovers. No undisclosed or unnecessary persistence.
9. **Review before release.** Audit security, permissions, dependencies, configuration impact, regression risks, and the installation/uninstallation paths. Do not ship merely because a local test passed.
10. **User control first.** Require informed consent for consequential changes. Avoid silent downloads, surprise background activity, invasive telemetry, or irreversible actions.
11. **Functioning is not verified.** A passing demo is not proof of correctness, compatibility, security, or reliability. Use appropriate independent checks and record remaining uncertainty.

## Before implementing a change

- Identify the actual user problem and intended behavior.
- List affected files, services, devices, accounts, and dependencies.
- Identify permissions, destructive effects, persistence, network calls, and privacy implications.
- Prefer the smallest practical change and a way to revert it.
- Explain relevant risks **before** proposing any commands or actions that create them.

## Before publishing a release

- [ ] Changes reviewed for purpose and unintended behavior.
- [ ] Permissions minimized; privileged operations justified.
- [ ] Dependencies and downloaded/executed scripts reviewed.
- [ ] Filesystem, configuration, service, network, and startup changes documented.
- [ ] Installation, upgrade, failure recovery, and uninstallation considered.
- [ ] Error handling and logging checked for safe behavior and sensitive data exposure.
- [ ] Appropriate tests run; results and untested scenarios recorded.
- [ ] Hardware, OS, and version compatibility claims supported by evidence.
- [ ] Known risks, limitations, and experimental features disclosed.
- [ ] No unexpected background services, telemetry, downloads, or irreversible actions.

If a checklist item cannot be satisfied, explicitly document the reason and risk before deciding whether the release is acceptable. **Never mark a check complete without evidence.**

## Scope and enforcement

Treat these principles as defaults in every future AI-assisted project. Each repository should carry a copy of or link to these rules and provide agent-specific instructions where supported. A document alone does **not** certify existing code as compliant: existing projects require a separate audit.

**Guiding principle:** We can vibe-code the implementation, but safety requires evidence, review, and user control.
