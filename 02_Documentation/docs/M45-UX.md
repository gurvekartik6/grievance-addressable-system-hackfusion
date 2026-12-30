# M45 — Civic experience redesign

A compact responsive shell serves the four existing workspaces. It preserves
case ownership, department scopes, dispute handling and the existing staff
enrollment workflow. The new deadline filters run against the existing
authorized case query before pagination (today uses India Standard Time).
Small district performance samples remain suppressed according to the
existing operational analytics privacy policy.

The citizen conversation preserves the explicit review and confirmation gate,
idempotency keys and conflict recovery. It discovers resumable server drafts
and offers a resume action without replacing typed answers. Offline answers
remain in the open tab only; sensitive drafts are not persisted to browser
storage. Photo/location evidence uses the existing consent and case-scoped
attachment workflow after registration. The existing authenticated session
mechanisms remain unchanged.

The staff directory separates departments, staff accounts and invitations
with client-side search and pagination over the authorized API response.
Invitation history remains subject to the existing server retention limit.
Independent reviewer access is conditional; this release does not grant
reviewers administrative access or enlarge the field officer case scope.

Real-device speech, live integrations, hosted checks and deployment
verification require their configured services. Static translation coverage
does not certify translations of arbitrary server-provided text.
