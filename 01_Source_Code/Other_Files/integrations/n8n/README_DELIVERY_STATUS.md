# JanSahayak AI — live communication delivery status

This workflow receives provider-confirmed terminal delivery observations from
the existing FastAPI application. It does not send Email, WhatsApp or SMS and
does not replace, call or modify those agents.

- Confirmed delivery is exported as `SUCCEEDED`.
- Confirmed provider non-delivery is exported as `FAILED`.
- SUCCEEDED completes normally; FAILED deliberately ends in a failed n8n
  execution so the execution list visibly shows green/red.
- Provider acceptance alone is not final delivery. No terminal event is sent
  until a verified provider callback confirms delivery or failure.

The payload contains only opaque notification/outbox references, channel, agent,
terminal status and timestamp. No message, citizen, contact, grievance or
provider credential data is sent.

## Import and configure

1. Import `JanSahayak_Delivery_Status_Monitor.json` into n8n.
2. On **Receive provider delivery status**, create a Header Auth credential:
   - Name: `Authorization`
   - Value: `Bearer <random-long-token>`
3. Save the workflow and copy its Production URL.
4. In the Render backend environment set:
   - `N8N_DELIVERY_STATUS_WEBHOOK_URL` = that HTTPS Production URL
   - `N8N_DELIVERY_STATUS_WEBHOOK_TOKEN` = the same token, without `Bearer `
5. Activate this workflow in n8n. The export is intentionally inactive and has
   no credentials embedded.
6. Deploy the backend commit. Do not change existing provider credentials,
   provider callback URLs, or `N8N_WEBHOOK_URL`.

The status export uses an independent outbox lane. If n8n is unavailable, the
backend retries the status export separately; provider callback processing and
message delivery are not blocked. A failed status export never changes the
underlying notification status.
