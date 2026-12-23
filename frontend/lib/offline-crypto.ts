'use client';

const DB = 'jansahayak-offline-workflows';
const STORE = 'metadata';
const SALT_KEY = 'device-kdf-salt';
const VERIFY_KEY = 'device-kdf-verifier';
const ITERATIONS = 310000;

function openMeta(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB, 3);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains('operations')) {
        const store = db.createObjectStore('operations', { keyPath: 'operationId' });
        store.createIndex('by-account-state', ['accountBinding', 'syncState']);
        store.createIndex('by-account-created', ['accountBinding', 'createdAtClient']);
      }
      if (!db.objectStoreNames.contains(STORE)) db.createObjectStore(STORE);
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
    request.onerror = () => reject(request.error);
  });
}

function toBase64(bytes: Uint8Array): string {
  let binary = '';
  bytes.forEach(byte => { binary += String.fromCharCode(byte); });
  return btoa(binary);
}
function fromBase64(value: string): Uint8Array {
  return Uint8Array.from(atob(value), char => char.charCodeAt(0));
}

/** Copy bytes into a guaranteed ArrayBuffer for WebCrypto BufferSource typing. */
function toArrayBuffer(bytes: Uint8Array): ArrayBuffer {
  const buffer = new ArrayBuffer(bytes.byteLength);
  new Uint8Array(buffer).set(bytes);
  return buffer;
}
async function derive(passphrase: string, salt: Uint8Array): Promise<CryptoKey> {
  if (passphrase.length < 12) throw new Error('Use a device passphrase of at least 12 characters.');
  const material = await crypto.subtle.importKey('raw', toArrayBuffer(new TextEncoder().encode(passphrase)), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey(
    { name: 'PBKDF2', salt: toArrayBuffer(salt), iterations: ITERATIONS, hash: 'SHA-256' },
    material,
    { name: 'AES-GCM', length: 256 },
    false,
    ['encrypt', 'decrypt'],
  );
}

async function getSalt(create: boolean): Promise<Uint8Array | null> {
  const db = await openMeta();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, create ? 'readwrite' : 'readonly');
    const store = tx.objectStore(STORE);
    const request = store.get(SALT_KEY);
    request.onsuccess = () => {
      if (request.result) resolve(fromBase64(request.result as string));
      else if (create) {
        const salt = crypto.getRandomValues(new Uint8Array(16));
        store.put(toBase64(salt), SALT_KEY);
        resolve(salt);
      } else resolve(null);
    };
    request.onerror = () => reject(request.error);
    tx.oncomplete = () => db.close();
    tx.onerror = () => { db.close(); reject(tx.error); };
  });
}

export async function hasOfflineDeviceEncryption(): Promise<boolean> {
  return Boolean(await getSalt(false));
}

export async function initializeOfflineDevice(passphrase: string): Promise<void> {
  if (!globalThis.crypto?.subtle || !globalThis.indexedDB) throw new Error('Secure offline storage is unavailable.');
  const existing = await getSalt(false);
  if (existing) throw new Error('This device already has an offline encryption setup. Unlock it instead.');
  const salt = await getSalt(true);
  if (!salt) throw new Error('Could not initialize device encryption.');
  const key = await derive(passphrase, salt);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const verifier = await crypto.subtle.encrypt({ name: 'AES-GCM', iv: toArrayBuffer(iv) }, key, toArrayBuffer(new TextEncoder().encode('jansahayak-offline-device-v1')));
  const db = await openMeta();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).put({ iv: toBase64(iv), data: toBase64(new Uint8Array(verifier)) }, VERIFY_KEY);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}

export async function unlockOfflineDevice(passphrase: string): Promise<void> {
  const salt = await getSalt(false);
  if (!salt) throw new Error('Offline device encryption has not been initialized.');
  const key = await derive(passphrase, salt);
  const db = await openMeta();
  const verifier = await new Promise<{ iv: string; data: string } | undefined>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readonly');
    const req = tx.objectStore(STORE).get(VERIFY_KEY);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
    tx.oncomplete = () => db.close();
  });
  if (!verifier) throw new Error('Offline device verifier is missing; recovery is required.');
  try {
    const clear = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: toArrayBuffer(fromBase64(verifier.iv)) }, key, toArrayBuffer(fromBase64(verifier.data)));
    if (new TextDecoder().decode(clear) !== 'jansahayak-offline-device-v1') throw new Error('Invalid verifier');
  } catch {
    throw new Error('Incorrect offline device passphrase.');
  }
}

export async function encryptOfflineValue(value: unknown, passphrase: string): Promise<string> {
  const salt = await getSalt(false);
  if (!salt) throw new Error('Initialize offline device encryption before saving private data.');
  const key = await derive(passphrase, salt);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const plaintext = new TextEncoder().encode(JSON.stringify(value));
  const ciphertext = await crypto.subtle.encrypt({ name: 'AES-GCM', iv: toArrayBuffer(iv) }, key, toArrayBuffer(plaintext));
  return JSON.stringify({ v: 1, alg: 'A256GCM', iv: toBase64(iv), data: toBase64(new Uint8Array(ciphertext)) });
}

export async function decryptOfflineValue<T>(envelope: string, passphrase: string): Promise<T> {
  const salt = await getSalt(false);
  if (!salt) throw new Error('Offline device encryption is not initialized.');
  const parsed = JSON.parse(envelope) as { v: number; alg: string; iv: string; data: string };
  if (parsed.v !== 1 || parsed.alg !== 'A256GCM') throw new Error('Unsupported encrypted offline record.');
  const key = await derive(passphrase, salt);
  const plaintext = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: toArrayBuffer(fromBase64(parsed.iv)) }, key, toArrayBuffer(fromBase64(parsed.data)));
  return JSON.parse(new TextDecoder().decode(plaintext)) as T;
}

export async function resetOfflineDeviceEncryption(): Promise<void> {
  const db = await openMeta();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).delete(SALT_KEY);
    tx.objectStore(STORE).delete(VERIFY_KEY);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}


/** Encrypt binary evidence locally without base64 expansion. */
export async function encryptOfflineBlob(file: Blob, passphrase: string): Promise<Blob> {
  const salt = await getSalt(false);
  if (!salt) throw new Error('Initialize offline device encryption before saving private evidence.');
  if (!file.size || file.size > 15 * 1024 * 1024) throw new Error('Evidence must be between 1 byte and 15 MB.');
  const key = await derive(passphrase, salt);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const clear = await file.arrayBuffer();
  const cipher = await crypto.subtle.encrypt({ name: 'AES-GCM', iv: toArrayBuffer(iv) }, key, clear);
  const envelope = new Uint8Array(12 + cipher.byteLength);
  envelope.set(iv, 0);
  envelope.set(new Uint8Array(cipher), 12);
  return new Blob([envelope], { type: 'application/octet-stream' });
}

export async function decryptOfflineBlob(envelope: Blob, passphrase: string, mediaType: string): Promise<Blob> {
  const salt = await getSalt(false);
  if (!salt) throw new Error('Offline device encryption is not initialized.');
  if (envelope.size < 29 || envelope.size > 15 * 1024 * 1024 + 64) throw new Error('Encrypted evidence envelope is invalid.');
  const key = await derive(passphrase, salt);
  const bytes = new Uint8Array(await envelope.arrayBuffer());
  try {
    const clear = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: toArrayBuffer(bytes.slice(0, 12)) }, key, toArrayBuffer(bytes.slice(12)));
    return new Blob([clear], { type: mediaType });
  } catch {
    throw new Error('Could not decrypt offline evidence.');
  }
}
