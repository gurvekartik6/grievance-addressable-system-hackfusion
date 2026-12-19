# M17: staff login and citizen conversations
The CSV contains 20 non-operational synthetic addresses. Startup imports references only, never grants or delivery targets. Under Staff accounts, administrators issue a single-use invitation for a specific department and verified email. Staff authenticate with the identity provider first, then redeem the code once; the API binds the code to the exact verified email, portal, and department and consumes it transactionally. Department administrators cannot be provisioned by email approval alone. Existing accounts are not merged or converted.

Configure Auth0 post-login Action to emit signed access token claims for email and a boolean verified flag. Set OIDC_EMAIL_CLAIM and OIDC_EMAIL_VERIFIED_CLAIM to the exact claim names in Render. Do this before the new staff member signs in. Existing bound staff are managed under Advanced staff administration.

Citizen chat saves and recovers private drafts using the existing server APIs. Speech synthesis is optional and device-dependent.

WhatsApp, SMS and email delivery need actual provider credentials, approved sender configuration, identity binding and consent. No messages are dispatched by this change. Gemini external processing remains restricted to approved synthetic data. Persistent login and expanded agent execution are not included.
