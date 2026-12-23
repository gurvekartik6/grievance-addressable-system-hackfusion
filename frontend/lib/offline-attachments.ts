'use client';

const DB = 'jansahayak-offline-workflows';
const VERSION = 3;
const STORE = 'attachments';

export type OfflineAttachment = {
  attachmentId: string;
  accountBinding: string;
  operationId: string;
  grievanceId: string;
  fileName: string;
  mediaType: string;
  size: number;
  encryptedBlob: Blob;
  createdAt: string;
  state: 'queued' | 'uploading' | 'uploaded' | 'failed';
  uploadId: string | null;
  uploadedBytes: number;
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
      if (!db.objectStoreNames.contains(STORE)) {
        const store = db.createObjectStore(STORE, { keyPath: 'attachmentId' });
        store.createIndex('by-account-state', ['accountBinding', 'state']);
        store.createIndex('by-operation', ['operationId']);
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function stageOfflineAttachment(input: {
  attachmentId: string; accountBinding: string; operationId: string; grievanceId: string; file: File;
  encryptedBlob: Blob;
}): Promise<void> {
  if (!input.accountBinding || !input.operationId || !input.attachmentId) throw new Error('Attachment ownership metadata is required.');
  if (!input.encryptedBlob.size || input.encryptedBlob.size > 15 * 1024 * 1024 + 64) throw new Error('Encrypted attachment must be between 1 byte and 15 MB.');
  const db = await openDb();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).add({
      attachmentId: input.attachmentId, accountBinding: input.accountBinding, operationId: input.operationId, grievanceId: input.grievanceId,
      fileName: input.file.name.slice(0, 180), mediaType: input.file.type || 'application/octet-stream',
      size: input.file.size, encryptedBlob: input.encryptedBlob, createdAt: new Date().toISOString(),
      state: 'queued', uploadId: null, uploadedBytes: 0,
    } satisfies OfflineAttachment);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}

export async function listOfflineAttachments(accountBinding: string): Promise<OfflineAttachment[]> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, 'readonly');
    const req = tx.objectStore(STORE).getAll();
    req.onsuccess = () => resolve((req.result as OfflineAttachment[]).filter(x => x.accountBinding === accountBinding));
    req.onerror = () => reject(req.error);
    tx.oncomplete = () => db.close();
  });
}

export async function updateOfflineAttachment(
  attachmentId: string, accountBinding: string, patch: Partial<Pick<OfflineAttachment, 'state' | 'uploadId' | 'uploadedBytes'>>,
): Promise<void> {
  const db = await openDb();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    const store = tx.objectStore(STORE);
    const req = store.get(attachmentId);
    req.onsuccess = () => {
      const current = req.result as OfflineAttachment | undefined;
      if (!current || current.accountBinding !== accountBinding) { reject(new Error('Attachment unavailable for this account.')); return; }
      store.put({ ...current, ...patch });
    };
    req.onerror = () => reject(req.error);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}

export async function removeOfflineAttachment(attachmentId: string, accountBinding: string): Promise<void> {
  const db = await openDb();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    const store = tx.objectStore(STORE);
    const req = store.get(attachmentId);
    req.onsuccess = () => {
      const current = req.result as OfflineAttachment | undefined;
      if (current?.accountBinding === accountBinding && current.state === 'uploaded') store.delete(attachmentId);
    };
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}
