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
  documentType: string | null;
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
  documentType?: string | null; encryptedBlob: Blob;
}): Promise<void> {
  if (!input.accountBinding || !input.operationId || !input.attachmentId) throw new Error('Attachment ownership metadata is required.');
  if (!input.encryptedBlob.size || input.encryptedBlob.size > 15 * 1024 * 1024 + 64) throw new Error('Encrypted attachment must be between 1 byte and 15 MB.');
  const db = await openDb();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).add({
      attachmentId: input.attachmentId, accountBinding: input.accountBinding, operationId: input.operationId, grievanceId: input.grievanceId,
      fileName: input.file.name.slice(0, 180), documentType: input.documentType || null,
      mediaType: input.file.type || 'application/octet-stream',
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


const apiBase = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000/api/v1';

async function api<T>(token: string, path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(apiBase + path, {
    method, headers: { Authorization: 'Bearer ' + token, Accept: 'application/json',
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'omit', cache: 'no-store', redirect: 'error',
  });
  if (!response.ok) throw new Error('Evidence synchronization failed (' + response.status + ').');
  return response.json() as Promise<T>;
}

/** Resume S3 multipart transfer by reconciling server-side ListParts on every run. */
export async function synchronizeOfflineAttachments(input: {
  accountBinding: string; passphrase: string; token: string;
}): Promise<{ uploaded: number; deferred: number }> {
  const { decryptOfflineBlob } = await import('./offline-crypto');
  const rows = await listOfflineAttachments(input.accountBinding);
  let uploaded = 0, deferred = 0;
  for (const row of rows) {
    if (row.state === 'uploaded') continue;
    try {
      const plain = await decryptOfflineBlob(row.encryptedBlob, input.passphrase, row.mediaType);
      const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', await plain.arrayBuffer())))
        .map(value => value.toString(16).padStart(2, '0')).join('');
      const started = await api<{ attachment_id: string; part_size: number; part_count: number; status: string }>(
        input.token, '/offline/attachments/initiate', 'POST', {
          grievance_id: row.grievanceId, attachment_id: row.attachmentId,
          file_name: row.fileName, content_type: row.mediaType, document_type: row.documentType,
          size_bytes: plain.size, sha256_hash: digest,
        });
      if (started.attachment_id !== row.attachmentId || started.part_count < 1 || started.part_count > 3) {
        throw new Error('Invalid attachment upload session.');
      }
      if (started.status === 'completed') {
        await updateOfflineAttachment(row.attachmentId, input.accountBinding, {
          state: 'uploaded', uploadedBytes: row.size,
        });
        uploaded++;
        continue;
      }
      await updateOfflineAttachment(row.attachmentId, input.accountBinding, {
        state: 'uploading', uploadId: row.attachmentId,
      });
      const remote = await api<{ parts: Array<{ part_number: number; etag: string; size: number }>; completed?: boolean }>(
        input.token, '/offline/attachments/' + row.attachmentId + '/parts');
      if (remote.completed) {
        await api(input.token, '/offline/attachments/' + row.attachmentId + '/complete', 'POST', { parts: [] });
        await updateOfflineAttachment(row.attachmentId, input.accountBinding, { state: 'uploaded', uploadedBytes: row.size });
        uploaded++;
        continue;
      }
      const known = new Map(remote.parts.map(part => [part.part_number, part]));
      const completed: Array<{ part_number: number; etag: string }> = [];
      let sent = remote.parts.reduce((sum, part) => sum + part.size, 0);
      for (let partNumber = 1; partNumber <= started.part_count; partNumber++) {
        const existing = known.get(partNumber);
        if (existing) {
          completed.push({ part_number: partNumber, etag: existing.etag });
          continue;
        }
        const start = (partNumber - 1) * started.part_size;
        const chunk = plain.slice(start, Math.min(plain.size, start + started.part_size));
        const signed = await api<{ url: string }>(
          input.token, '/offline/attachments/' + row.attachmentId + '/part-url', 'POST',
          { part_number: partNumber });
        const put = await fetch(signed.url, { method: 'PUT', body: chunk, credentials: 'omit' });
        const etag = put.headers.get('ETag');
        if (!put.ok || !etag) throw new Error('Part upload failed or object-storage CORS did not expose ETag.');
        completed.push({ part_number: partNumber, etag });
        sent += chunk.size;
        await updateOfflineAttachment(row.attachmentId, input.accountBinding, { uploadedBytes: sent });
      }
      await api(input.token, '/offline/attachments/' + row.attachmentId + '/complete', 'POST', { parts: completed });
      await updateOfflineAttachment(row.attachmentId, input.accountBinding, {
        state: 'uploaded', uploadedBytes: plain.size,
      });
      uploaded++;
    } catch {
      deferred++;
      await updateOfflineAttachment(row.attachmentId, input.accountBinding, { state: 'queued' }).catch(() => undefined);
    }
  }
  return { uploaded, deferred };
}
