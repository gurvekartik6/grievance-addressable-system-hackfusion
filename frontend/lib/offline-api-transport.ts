'use client';

import type { SyncReply, SyncTransport } from './offline-sync';

type Command = {
  operation_id: string; command_type: string; entity_type: string; entity_id: string;
  payload_version: number; base_version: number | null; depends_on: string[]; payload: unknown;
};

type ApiResult = { ok: boolean; status: number; body: unknown };

async function send(token: string, url: string, method: string, body: unknown, idempotencyKey?: string): Promise<ApiResult> {
  const headers: Record<string, string> = { Authorization: 'Bearer ' + token, Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (idempotencyKey) headers['Idempotency-Key'] = idempotencyKey;
  const response = await fetch((process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000/api/v1') + url, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'omit', cache: 'no-store', redirect: 'error',
  });
  let data: unknown = null;
  try { data = await response.json(); } catch { data = null; }
  return { ok: response.ok, status: response.status, body: data };
}

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid queued command payload.');
  return value as Record<string, unknown>;
}

async function dispatch(token: string, command: Command): Promise<SyncReply> {
  const payload = object(command.payload);
  let result: ApiResult;
  switch (command.command_type) {
    case 'CITIZEN_CREATE_DRAFT':
      result = await send(token, '/citizen/drafts', 'POST', payload, 'offline:' + command.operation_id);
      break;
    case 'DEPARTMENT_ASSIGN_OFFICER':
      result = await send(token, '/officer/grievances/' + encodeURIComponent(command.entity_id) + '/assign-officer', 'POST', payload, 'offline:' + command.operation_id);
      break;
    case 'OFFICER_CREATE_WORK_ORDER':
      result = await send(token, '/officer/grievances/' + encodeURIComponent(command.entity_id) + '/work-orders', 'POST', payload, 'offline:' + command.operation_id);
      break;
    case 'OFFICER_UPDATE_WORK_ORDER': {
      const orderId = String(payload.order_id ?? '');
      if (!/^[0-9a-f-]{36}$/i.test(orderId)) throw new Error('Invalid work-order reference.');
      const body = { version: payload.version, status: payload.status };
      result = await send(token, '/officer/grievances/' + encodeURIComponent(command.entity_id) + '/work-orders/' + orderId, 'PATCH', body, 'offline:' + command.operation_id);
      break;
    }
    case 'OFFICER_PROPOSE_RESOLUTION':
      return { operationId: command.operation_id, outcome: 'rejected', errorCode: 'RESOLUTION_PROPOSAL_REQUIRES_ONLINE_REVIEW' };
      break;
    case 'CITIZEN_ACCEPT_RESOLUTION':
      result = await send(token, '/citizen/grievances/' + encodeURIComponent(command.entity_id) + '/resolution/accept', 'POST', payload, 'offline:' + command.operation_id);
      break;
    case 'CITIZEN_DISPUTE_RESOLUTION':
      result = await send(token, '/citizen/grievances/' + encodeURIComponent(command.entity_id) + '/resolution/dispute', 'POST', payload, 'offline:' + command.operation_id);
      break;
    default:
      return { operationId: command.operation_id, outcome: 'rejected', errorCode: 'UNSUPPORTED_OFFLINE_COMMAND' };
  }

  if (result.ok) {
    const body = object(result.body ?? {});
    const receipt = String(body.draft_id ?? body.grievance_id ?? body.order_id ?? body.reference ?? command.entity_id);
    return { operationId: command.operation_id, outcome: 'acknowledged', receipt };
  }
  if (result.status === 409) return { operationId: command.operation_id, outcome: 'conflict', errorCode: 'SERVER_VERSION_OR_IDEMPOTENCY_CONFLICT' };
  if (result.status === 401) return { operationId: command.operation_id, outcome: 'rejected', errorCode: 'AUTHENTICATION_REQUIRED' };
  if (result.status === 403 || result.status === 404 || result.status === 422) {
    return { operationId: command.operation_id, outcome: 'rejected', errorCode: 'SERVER_AUTHORIZATION_OR_VALIDATION_REJECTED' };
  }
  throw new Error('Temporary synchronization failure (' + result.status + ').');
}

export function createJanSahayakSyncTransport(token: string): SyncTransport {
  if (!token) throw new Error('An active authenticated session is required for synchronization.');
  return async commands => {
    const replies: SyncReply[] = [];
    for (const command of commands) {
      try { replies.push(await dispatch(token, command)); }
      catch { throw new Error('Synchronization outcome is unknown. Retry with the same operation IDs.'); }
    }
    return replies;
  };
}
