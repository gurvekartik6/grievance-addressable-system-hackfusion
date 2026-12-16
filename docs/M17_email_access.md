# M17: staff login and citizen conversations
The CSV contains 20 non-operational synthetic addresses. Startup imports references only, never grants or delivery targets. Existing administrators can approve real email addresses under Staff accounts. A new identity with a signed verified email claim binds once to the approved role; no invitation code required. Existing accounts are not merged or converted. Legacy recovery remains available.

Configure Auth0 post-login Action to emit signed access token claims for email and a boolean verified flag. Set OIDC_EMAIL_CLAIM and OIDC_EMAIL_VERIFIED_CLAIM to the exact claim names in Render. Do this before the new staff member signs in. Existing bound staff are managed under Advanced staff administration.

Citizen chat saves and recovers private drafts using the existing server APIs. Speech synthesis is optional and device-dependent.

WhatsApp, SMS and email delivery need actual provider credentials, approved sender configuration, identity binding and consent. No messages are dispatched by this change. Gemini external processing remains restricted to approved synthetic data. Persistent login and expanded agent execution are not included.
