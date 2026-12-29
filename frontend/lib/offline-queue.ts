'use client';

/**
 * Durable metadata queue for offline workflow commands.
 *
 * IMPORTANT: payloads must be encrypted by the caller before enqueueing.
 * This module deliberately refuses plaintext command payloads and does not
 * know about authentication tokens. Server authorization remains authoritative.
 */

export type OfflineActorRole = 'citizen' | 'department' | 'officer' | 'administrator';
export type OfflineSyncState =
  | 'queued'
  | 'uploading'
  | 'acknowledged'
  | 'conflict'
  | 'rejected'
  | 'needs_user_action';

export type OfflineOperation = {
  operationId: string;
  accountBinding: string;
  actorRole: OfflineActorRole;
  entityType: string;
  entityId: string;
  commandType: string;
  payloadVersion: number;
  encryptedPayload: string;
  encryptionKeyId: string;
  baseVersion: number | null;
  dependsOn: string[];
  createdAtClient: string;
  attemptCount: number;
  nextAttemptAt: number;
  syncState: OfflineSyncState;
  lastErrorCode: string | null;
  serverReceipt: string | null;
  syncStartedAt?: number;
};

const DB_NAME = 'jansahayak-offline-workflows';
const DB_VERSION = 3;
const OPERATIONS = 'operations';
const META = 'metadata';

function validId(value: string): boolean {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
}

function validateOperation(value: OfflineOperation): void {
  if (!value || !validId(value.operationId)) throw new Error('Invalid offline operation ID.');
  if (!value.accountBinding || value.accountBinding.length > 180) throw new Error('Invalid account binding.');
  if (!['citizen', 'department', 'officer', 'administrator'].includes(value.actorRole)) throw new Error('Invalid actor role.');
  for (const field of [value.entityType, value.entityId, value.commandType, value.encryptionKeyId]) {
    if (typeof field !== 'string' || !field.trim() || field.length > 180) throw new Error('Invalid offline operation metadata.');
  }
  if (!Number.isSafeInteger(value.payloadVersion) || value.payloadVersion < 1) throw new Error('Invalid payload version.');
  if (typeof value.encryptedPayload !== 'string' || !value.encryptedPayload || value.encryptedPayload.length > 2_000_000) {
    throw new Error('An encrypted payload is required.');
  }
  if (value.baseVersion !== null && (!Number.isSafeInteger(value.baseVersion) || value.baseVersion < 0)) {
    throw new Error('Invalid base version.');
  }
  if (!Array.isArray(value.dependsOn) || value.dependsOn.some(id => !validId(id)) || new Set(value.dependsOn).size !== value.dependsOn.length) {
    throw new Error('Invalid operation dependencies.');
  }
  if (value.dependsOn.includes(value.operationId)) throw new Error('An operation cannot depend on itself.');
  if (!Number.isFinite(Date.parse(value.createdAtClient))) throw new Error('Invalid operation timestamp.');
  if (!Number.isSafeInteger(value.attemptCount) || value.attemptCount < 0) throw new Error('Invalid attempt count.');
  if (!Number.isFinite(value.nextAttemptAt) || value.nextAttemptAt < 0) throw new Error('Invalid retry time.');
  if (value.syncState !== 'queued') throw new Error('New operations must start queued.');
  if (value.lastErrorCode !== null || value.serverReceipt !== null) throw new Error('New operations cannot contain server results.');
}

function openDatabase(): Promise<IDBDatabase> {
  if (typeof indexedDB === 'undefined') return Promise.reject(new Error('Offline storage is unavailable in this browser.'));
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(OPERATIONS)) {
        const store = db.createObjectStore(OPERATIONS, { keyPath: 'operationId' });
        store.createIndex('by-account-state', ['accountBinding', 'syncState'], { unique: false });
        store.createIndex('by-account-created', ['accountBinding', 'createdAtClient'], { unique: false });
      }
      if (!db.objectStoreNames.contains(META)) db.createObjectStore(META);
      if (!db.objectStoreNames.contains('attachments')) {
        const store = db.createObjectStore('attachments', { keyPath: 'attachmentId' });
        store.createIndex('by-account-state', ['accountBinding', 'state']);
        store.createIndex('by-operation', ['operationId']);
      }
      if (!db.objectStoreNames.contains('snapshots')) {
        const store = db.createObjectStore('snapshots', { keyPath: 'snapshotId' });
        store.createIndex('by-account-resource', ['accountBinding', 'resource']);
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error('Could not open offline storage.'));
    request.onblocked = () => reject(new Error('Offline storage upgrade is blocked by another open tab.'));
  });
}

function transact<T>(
  storeName: string,
  mode: IDBTransactionMode,
  action: (store: IDBObjectStore, resolve: (value: T) => void, reject: (reason: unknown) => void) => void,
): Promise<T> {
  return openDatabase().then(db => new Promise<T>((resolve, reject) => {
    const tx = db.transaction(storeName, mode);
    let result: T;
    let settled = false;
    const done = (value: T) => { result = value; };
    action(tx.objectStore(storeName), done, reject);
    tx.oncomplete = () => { db.close(); if (!settled) { settled = true; resolve(result); } };
    tx.onerror = () => { db.close(); if (!settled) { settled = true; reject(tx.error ?? new Error('Offline storage transaction failed.')); } };
    tx.onabort = () => { db.close(); if (!settled) { settled = true; reject(tx.error ?? new Error('Offline storage transaction aborted.')); } };
  }));
}

export async function enqueueOfflineOperation(operation: OfflineOperation): Promise<OfflineOperation> {
  validateOperation(operation);
  return transact<OfflineOperation>(OPERATIONS, 'readwrite', (store, resolve, reject) => {
    const request = store.get(operation.operationId);
    request.onsuccess = () => {
      const existing = request.result as OfflineOperation | undefined;
      if (existing) {
        const same = existing.accountBinding === operation.accountBinding
          && existing.actorRole === operation.actorRole
          && existing.entityType === operation.entityType
          && existing.entityId === operation.entityId
          && existing.commandType === operation.commandType
          && existing.encryptedPayload === operation.encryptedPayload;
        if (same) resolve(existing);
        else reject(new Error('Operation ID is already used by a different command.'));
        return;
      }
      store.add(operation);
      resolve(operation);
    };
    request.onerror = () => reject(request.error ?? new Error('Could not check operation ID.'));
  });
}

export async function listOfflineOperations(
  accountBinding: string,
  states?: OfflineSyncState[],
): Promise<OfflineOperation[]> {
  if (!accountBinding) throw new Error('Account binding is required.');
  return transact<OfflineOperation[]>(OPERATIONS, 'readonly', (store, resolve, reject) => {
    const request = store.getAll();
    request.onsuccess = () => {
      const rows = (request.result as OfflineOperation[])
        .filter(row => row.accountBinding === accountBinding && (!states || states.includes(row.syncState)))
        .sort((a, b) => a.createdAtClient.localeCompare(b.createdAtClient));
      resolve(rows);
    };
    request.onerror = () => reject(request.error ?? new Error('Could not read offline operations.'));
  });
}

export async function updateOfflineOperation(
  operationId: string,
  accountBinding: string,
  update: (current: OfflineOperation) => OfflineOperation,
): Promise<OfflineOperation> {
  if (!validId(operationId) || !accountBinding) throw new Error('Invalid operation lookup.');
  return transact<OfflineOperation>(OPERATIONS, 'readwrite', (store, resolve, reject) => {
    const request = store.get(operationId);
    request.onsuccess = () => {
      const current = request.result as OfflineOperation | undefined;
      if (!current || current.accountBinding !== accountBinding) {
        reject(new Error('Offline operation is unavailable for this account.'));
        return;
      }
      const next = update(current);
      if (next.operationId !== current.operationId || next.accountBinding !== current.accountBinding
        || next.encryptedPayload !== current.encryptedPayload || next.actorRole !== current.actorRole) {
        reject(new Error('Immutable offline operation fields cannot be changed.'));
        return;
      }
      store.put(next);
      resolve(next);
    };
    request.onerror = () => reject(request.error ?? new Error('Could not update offline operation.'));
  });
}

export async function claimQueuedOfflineOperation(operationId: string, accountBinding: string, now = Date.now()): Promise<OfflineOperation | null> {
  if (!validId(operationId) || !accountBinding) throw new Error('Invalid operation claim.');
  return transact<OfflineOperation | null>(OPERATIONS, 'readwrite', (store, resolve, reject) => {
    const request = store.getAll();
    request.onsuccess = () => {
      const rows = request.result as OfflineOperation[];
      const current = rows.find(row => row.operationId === operationId && row.accountBinding === accountBinding);
      if (!current || current.syncState !== 'queued' || current.nextAttemptAt > now) { resolve(null); return; }
      const acknowledged = new Set(rows.filter(row => row.accountBinding === accountBinding && row.syncState === 'acknowledged').map(row => row.operationId));
      if (!current.dependsOn.every(id => acknowledged.has(id))) { resolve(null); return; }
      const claimed: OfflineOperation = { ...current, syncState: 'uploading', attemptCount: current.attemptCount + 1, syncStartedAt: now };
      store.put(claimed); resolve(claimed);
    };
    request.onerror = () => reject(request.error ?? new Error('Could not claim offline operation.'));
  });
}

export async function getReadyOfflineOperations(
  accountBinding: string,
  now = Date.now(),
): Promise<OfflineOperation[]> {
  const rows = await listOfflineOperations(accountBinding, ['queued']);
  const acknowledged = new Set(
    (await listOfflineOperations(accountBinding, ['acknowledged'])).map(row => row.operationId),
  );
  return rows.filter(row => row.nextAttemptAt <= now && row.dependsOn.every(id => acknowledged.has(id)));
}

export async function clearAcknowledgedOfflineOperations(
  accountBinding: string,
  olderThan: number,
): Promise<number> {
  if (!accountBinding || !Number.isFinite(olderThan)) throw new Error('Invalid cleanup request.');
  return transact<number>(OPERATIONS, 'readwrite', (store, resolve, reject) => {
    const request = store.getAll();
    request.onsuccess = () => {
      const rows = request.result as OfflineOperation[];
      let removed = 0;
      for (const row of rows) {
        const isDependency = rows.some(other => other.accountBinding === accountBinding
          && other.syncState !== 'acknowledged' && other.dependsOn.includes(row.operationId));
        if (row.accountBinding === accountBinding && row.syncState === 'acknowledged'
          && !isDependency && Date.parse(row.createdAtClient) < olderThan) {
          store.delete(row.operationId);
          removed++;
        }
      }
      resolve(removed);
    };
    request.onerror = () => reject(request.error ?? new Error('Could not clean acknowledged operations.'));
  });
}
