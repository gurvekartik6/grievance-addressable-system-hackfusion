# M42.3 — Offline-first citizen portal

## Implementation and privacy boundary

Installable web manifest, 192/512 PNG icons, versioned root service worker, and a separate small public offline guide in English, Hindi, Marathi, Gujarati and Telugu. The guide contains public information, FAQs and citizen workflow instructions. Public navigation requests use the network first and fall back to this guide when the network fails. This is intentionally **not** a cache of Next.js rendered pages or authenticated application code. It works after a successful first online visit and service-worker activation. Browser install support varies; the UI provides the browser-menu alternative.

The service worker precaches only an explicit allowlist of static public assets, using credential-free GETs, and never caches API responses, session cookies, tokens, private pages, RSC payloads, grievance text or staff data. No IndexedDB database, localStorage complaint records, background sync or automatic submission. Only the non-sensitive low-data preference is persisted. The browser may still retain existing server-managed session cookies as before; the PWA does not copy or cache them.

The authenticated citizen conversation remains mounted while switching citizen workspace panels. During an interruption, answers can be prepared in memory in that open authenticated tab; category selection uses the catalog already in memory, or waits for reconnection. Closing/reloading the tab, sign-out or session expiry can lose unsaved answers. Previously saved server drafts remain recoverable after reauthentication. Do not promise cold-start private offline access or persistent offline grievance storage.

Online draft save/review is explicitly triggered after connectivity returns. It does not confirm or register a grievance. The citizen still selects the category and clicks the existing submission confirmation. The new optional create-draft idempotency key is scoped to the citizen and original request digest; it records only the draft identifier. A retry resolves the same owned draft, rather than creating another. PATCH recovery compares the saved version and fields and refuses an incompatible concurrent change. A lost confirmation response exposes status recovery and, if appropriate, an explicit retry of the exact original idempotency key and payload. It never replays automatically. The existing authorization, protected-case policy, version checks, and confirm key remain unchanged.

Low data mode is manually selectable, with initial automatic preference from Save-Data/slow connection where available. It avoids automatic advisory calls and voice recognition in the conversation, pauses citizen progress polling, disables link prefetch and reduces motion/decorative visual elements. It is not a guarantee of a measured bandwidth saving. Browser connectivity indicators are hints, not proof of backend availability.

## Acceptance scenarios (M43)

1. Production Next build under Node 22, HTTPS, manifest and icon sizes, SW registration and cache activation.
2. Install/uninstall on supported desktop and Android browsers; add to home screen on iOS where supported.
3. Cache inspection: only public allowlisted paths, no tokens/API/private HTML; offline guide opens in all five languages; direct auth callback and private route remain network-only.
4. Sign in as isolated citizen while online, enter the conversation, go offline, enter description/locality/name, choose a cached category if present, verify no submit or background requests. Navigate citizen panels and return; answers remain in the open tab.
5. Reconnect, explicitly save/review; verify actual draft version and category, then explicitly confirm. One grievance only. Test missing categories, loss during create/PATCH, stale version, lost confirm response, duplicate retry, expired session, sign-out and reload.
6. Verify no client storage contains complaint content, and server-saved drafts are recoverable only by their owner.
7. Test low data preference, offline status, all languages, keyboard/large-text, dark theme, narrow mobile widths and no new horizontal overflow.
8. Existing normal online citizen, reviewer, supervisor, field officer and administrator workflows remain intact.

No new external service, Python/npm package, database migration or provider credential is required. No browser acceptance run or live installation has been verified by this source-only increment.

When updating offline guide text, icons or CSS, increment the public cache version in `frontend/public/sw.js`. An old worker remains active until its clients close. The offline guide opens in a separate tab so an open citizen conversation is not discarded by that link. If a draft has a conflicting server version, use the authenticated draft recovery flow instead of overwriting changes from another session. After a reload, recover an already submitted receipt before creating a replacement complaint. Idempotency applies to the same draft/request key, not to different drafts that happen to describe similar issues.
