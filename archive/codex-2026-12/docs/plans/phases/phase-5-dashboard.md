# Phase 5 implementation plan — Dashboard and workflows

**Depends on** Phases 2–4. **Requirements** F6, N1, N2.

**Verified increment** A responsive navigation shell, overview, capture workspace, findings workspace and full-page assistant now share the same visual system. Browser tests at 390 and 1440 px exercised upload, triage, export, multi-source answers, abstention and clearing the conversation.

- [ ] Map the operator journeys for capture analysis, results and explanations, knowledge questions, findings review and report download. Define page navigation and reusable UI states.
- [ ] Introduce typed frontend API clients using backend schemas. Keep provider addresses and credentials server-side. Show request IDs with actionable failures.
- [ ] Redesign the UI around accessible forms and evidence views. Add upload progress, durable job status, honest data availability, chart labels, citation links and clear empty or failure states.
- [ ] Use browser tests with stable seeds for successful, rejected and degraded workflows. Check keyboard operation, focus, responsive layouts and busy states.
- [ ] Retire archived UI references when controls and verified workflows have migrated. Audit bundle dependencies and document the resulting page map.

**Exit criteria** Browser tests complete the four core workflows from clean state on desktop and a narrow viewport. An operator can recover from an interrupted job or degraded provider and locate the supporting evidence.
