'use client';

import { decryptOfflineValue } from './offline-crypto';
import { claimQueuedOfflineOperation, getReadyOfflineOperations, listOfflineOperations, updateOfflineOperation, type OfflineOperation } from './offline-queue';

export type SyncReply = {
  operationId: string;
  outcome: 'acknowledged' | 'conflict' | 'rejected' | 'deferred';
  receipt?: string;
  errorCode?: string;
};

export type SyncTransport = (operations: Array<{
  operation_id: string; command_type: string; entity_type: string; entity_id: string;
  payload_version: number; base_version: number | null; depends_on: string[]; payload: unknown;
}>) => Promise<SyncReply[]>;

export type SyncSummary = { acknowledged: number; conflicts: number; rejected: number; deferred: number };

export async function synchronizeOfflineOperations(input: {
  accountBinding: string;
  passphrase: string;
  transport: SyncTransport;
  batchSize?: number;
}): Promise<SyncSummary> {
  const batchSize = Math.max(1, Math.min(input.batchSize ?? 10, 25));
  // Recover only expired leases; do not requeue another tab's live upload.
  const interrupted = await listOfflineOperations(input.accountBinding, ['uploading']);
  const leaseExpiry = Date.now() - 10 * 60_000;
  for (const operation of interrupted) {
    if (operation.syncStartedAt !== undefined && operation.syncStartedAt > leaseExpiry) continue;
    await updateOfflineOperation(operation.operationId, input.accountBinding, current => ({
      ...current, syncState: 'queued', syncStartedAt: undefined, lastErrorCode: 'RECOVERED_INTERRUPTED_SYNC',
    }));
  }
  const summary: SyncSummary = { acknowledged: 0, conflicts: 0, rejected: 0, deferred: 0 };
  // Multiple rounds allow a profile -> draft -> explicit confirmation chain to
  // complete in one user-triggered synchronization, while preserving order.
  for (let round = 0; round < 5; round++) {
    const ready = (await getReadyOfflineOperations(input.accountBinding)).slice(0, batchSize);
    if (!ready.length) break;

    const batch: OfflineOperation[] = [];
    const payloads = [];
    for (const candidate of ready) {
      const operation = await claimQueuedOfflineOperation(candidate.operationId, input.accountBinding);
      if (!operation) continue;
      try {
        const payload = await decryptOfflineValue<unknown>(operation.encryptedPayload, input.passphrase);
        batch.push(operation);
        payloads.push({ operation_id: operation.operationId, command_type: operation.commandType,
          entity_type: operation.entityType, entity_id: operation.entityId,
          payload_version: operation.payloadVersion, base_version: operation.baseVersion,
          depends_on: operation.dependsOn, payload });
      } catch {
        summary.deferred++;
        await updateOfflineOperation(operation.operationId, input.accountBinding, current => ({
          ...current, syncState: 'needs_user_action', syncStartedAt: undefined,
          lastErrorCode: 'OFFLINE_UNLOCK_OR_DECRYPT_FAILED',
        }));
      }
    }
    if (!batch.length) continue;

    let replies: SyncReply[];
    try {
      replies = await input.transport(payloads);
    } catch {
      for (const operation of batch) {
        await updateOfflineOperation(operation.operationId, input.accountBinding, current => ({
          ...current, syncState: 'queued', syncStartedAt: undefined, lastErrorCode: 'SYNC_TRANSPORT_UNKNOWN',
          nextAttemptAt: Date.now() + Math.min(60 * 60_000, 2 ** Math.min(current.attemptCount, 10) * 1000),
        }));
      }
      summary.deferred += batch.length;
      break;
    }

    const byId = new Map(replies.map(reply => [reply.operationId, reply]));
    for (const operation of batch) {
      const reply = byId.get(operation.operationId);
      if (!reply) {
        summary.deferred++;
        await updateOfflineOperation(operation.operationId, input.accountBinding, current => ({
          ...current, syncState: 'queued', syncStartedAt: undefined, lastErrorCode: 'SYNC_REPLY_MISSING',
          nextAttemptAt: Date.now() + 5000,
        }));
        continue;
      }
      if (reply.outcome === 'acknowledged') {
        summary.acknowledged++;
        await updateOfflineOperation(operation.operationId, input.accountBinding, current => ({
          ...current, syncState: 'acknowledged', syncStartedAt: undefined, serverReceipt: reply.receipt ?? null, lastErrorCode: null,
        }));
      } else if (reply.outcome === 'deferred') {
        summary.deferred++;
        await updateOfflineOperation(operation.operationId, input.accountBinding, current => ({
          ...current, syncState: 'queued', syncStartedAt: undefined, lastErrorCode: reply.errorCode ?? 'DEPENDENCY_NOT_ACKNOWLEDGED',
          nextAttemptAt: Date.now() + 5000,
        }));
      } else if (reply.outcome === 'conflict') {
        summary.conflicts++;
        await updateOfflineOperation(operation.operationId, input.accountBinding, current => ({
          ...current, syncState: 'conflict', syncStartedAt: undefined, lastErrorCode: reply.errorCode ?? 'SERVER_VERSION_CONFLICT',
        }));
      } else {
        summary.rejected++;
        await updateOfflineOperation(operation.operationId, input.accountBinding, current => ({
          ...current, syncState: 'rejected', syncStartedAt: undefined, lastErrorCode: reply.errorCode ?? 'SERVER_REJECTED',
        }));
      }
    }
    if (replies.some(reply => reply.outcome === 'deferred')) break;
  }
  const remaining = await listOfflineOperations(input.accountBinding, ['queued', 'uploading']);
  summary.deferred = Math.max(summary.deferred, remaining.length);
  return summary;
}
