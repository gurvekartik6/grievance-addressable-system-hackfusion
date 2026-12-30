'use client';

import { decryptOfflineValue, encryptOfflineValue } from './offline-crypto';

const DB = 'jansahayak-offline-workflows';
const VERSION = 3;
const STORE = 'snapshots';

export type OfflineSnapshot<T = unknown> = {
  snapshotId: string;
  accountBinding: string;
  role: 'citizen' | 'department' | 'officer' | 'administrator';
  resource: string;
  encryptedPayload: string;
  serverVersion: string | null;
  fetchedAt: string;
  expiresAt: string;
};

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains('operations')) {
        const store = db.createObjectStore('operations', { keyPath: 'operationId' });
        store.createIndex('by-account-state', ['accountBinding', 'syncState']);
        store.createIndex('by-account-created', ['accountBinding', 'createdAtClient']);
      }
      if (!db.objectStoreNames.contains('metadata')) db.createObjectStore('metadata');
      if (!db.objectStoreNames.contains('attachments')) {
        const store = db.createObjectStore('attachments', { keyPath: 'attachmentId' });
        store.createIndex('by-account-state', ['accountBinding', 'state']);
        store.createIndex('by-operation', ['operationId']);
      }
      if (!db.objectStoreNames.contains('snapshots')) {
        const store = db.createObjectStore('snapshots', { keyPath: 'snapshotId' });
        store.createIndex('by-account-resource', ['accountBinding', 'resource']);
      }
      if (!db.objectStoreNames.contains('attachments')) {
        const store = db.createObjectStore('attachments', { keyPath: 'attachmentId' });
        store.createIndex('by-account-state', ['accountBinding', 'state']);
        store.createIndex('by-operation', ['operationId']);
      }
      if (!db.objectStoreNames.contains(STORE)) {
        const store = db.createObjectStore(STORE, { keyPath: 'snapshotId' });
        store.createIndex('by-account-resource', ['accountBinding', 'resource']);
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function saveOfflineSnapshot<T>(input: {
  accountBinding: string; role: OfflineSnapshot['role']; resource: string;
  value: T; passphrase: string; serverVersion?: string | null; ttlMs?: number;
}): Promise<void> {
  if (!input.accountBinding || !input.resource || input.resource.length > 180) throw new Error('Invalid snapshot scope.');
  const now = Date.now();
  const row: OfflineSnapshot = {
    snapshotId: input.role + ':' + input.accountBinding + ':' + input.resource,
    accountBinding: input.accountBinding, role: input.role, resource: input.resource,
    encryptedPayload: await encryptOfflineValue(input.value, input.passphrase),
    serverVersion: input.serverVersion ?? null, fetchedAt: new Date(now).toISOString(),
    expiresAt: new Date(now + Math.min(input.ttlMs ?? 24 * 60 * 60_000, 7 * 24 * 60 * 60_000)).toISOString(),
  };
  const db = await openDb();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).put(row);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}

export async function readOfflineSnapshot<T>(input: {
  accountBinding: string; role: OfflineSnapshot['role']; resource: string; passphrase: string;
}): Promise<{ value: T; fetchedAt: string; expired: boolean } | null> {
  const db = await openDb();
  const row = await new Promise<OfflineSnapshot | undefined>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readonly');
    const req = tx.objectStore(STORE).get(input.role + ':' + input.accountBinding + ':' + input.resource);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
    tx.oncomplete = () => db.close();
  });
  if (!row || row.accountBinding !== input.accountBinding || row.role !== input.role) return null;
  return {
    value: await decryptOfflineValue<T>(row.encryptedPayload, input.passphrase),
    fetchedAt: row.fetchedAt,
    expired: Date.parse(row.expiresAt) <= Date.now(),
  };
}

export async function clearOfflineSnapshots(accountBinding: string): Promise<void> {
  const db = await openDb();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    const store = tx.objectStore(STORE);
    const req = store.getAll();
    req.onsuccess = () => (req.result as OfflineSnapshot[]).filter(row => row.accountBinding === accountBinding).forEach(row => store.delete(row.snapshotId));
    req.onerror = () => reject(req.error);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}
