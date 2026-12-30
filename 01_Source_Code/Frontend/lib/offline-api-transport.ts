'use client';

import type { SyncReply, SyncTransport } from './offline-sync';

type Command = {
  operation_id: string; command_type: string; entity_type: string; entity_id: string;
  payload_version: number; base_version: number | null; depends_on: string[]; payload: unknown;
};

export function createJanSahayakSyncTransport(token: string): SyncTransport {
  if (!token) throw new Error('An active authenticated session is required for synchronization.');
  return async commands => {
    const response = await fetch((process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000/api/v1') + '/offline/sync', {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        protocol_version: 1,
        operations: commands.map(command => ({
          operation_id: command.operation_id,
          command_type: command.command_type,
          entity_type: command.entity_type,
          entity_id: command.command_type === 'CITIZEN_CREATE_DRAFT' ? null : command.entity_id || null,
          payload_version: command.payload_version,
          base_version: command.base_version,
          payload: command.payload,
          depends_on: command.depends_on,
        })),
      }),
      credentials: 'omit',
      cache: 'no-store',
      redirect: 'error',
    });
    if (!response.ok) {
      if (response.status === 401 || response.status === 403 || response.status === 413 || response.status === 422) {
        throw new Error('Offline synchronization rejected (' + response.status + ').');
      }
      throw new Error('Offline synchronization outcome is unknown (' + response.status + ').');
    }
    const body = await response.json() as { protocol_version?: number; results?: Array<{
      operation_id: string; outcome: 'acknowledged' | 'conflict' | 'rejected' | 'deferred';
      receipt?: unknown; error_code?: string;
    }> };
    if (body.protocol_version !== 1 || !Array.isArray(body.results)) {
      throw new Error('Invalid offline synchronization response.');
    }
    const expected = new Set(commands.map(command => command.operation_id));
    const seen = new Set<string>();
    for (const item of body.results) {
      if (!item || typeof item.operation_id !== 'string' || !expected.has(item.operation_id) || seen.has(item.operation_id)
        || !['acknowledged', 'conflict', 'rejected', 'deferred'].includes(item.outcome)) throw new Error('Invalid offline synchronization result entry.');
      seen.add(item.operation_id);
    }
    if (seen.size !== expected.size) throw new Error('Offline synchronization response omitted an operation result.');
    return body.results.map(item => ({
      operationId: item.operation_id,
      outcome: item.outcome === 'acknowledged' ? 'acknowledged' as const
        : item.outcome === 'conflict' ? 'conflict' as const
        : item.outcome === 'deferred' ? 'deferred' as const
        : 'rejected' as const,
      receipt: item.receipt === undefined ? undefined : JSON.stringify(item.receipt),
      errorCode: item.error_code,
    })) satisfies SyncReply[];
  };
}
