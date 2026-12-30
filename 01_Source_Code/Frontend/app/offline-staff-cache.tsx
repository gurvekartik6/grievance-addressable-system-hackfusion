'use client';

import { useEffect, useRef, useState } from 'react';
import { draftSlot } from '../lib/private-draft';
import { readOfflineSnapshot, saveOfflineSnapshot } from '../lib/offline-snapshots';
import { synchronizeOfflineOperations } from '../lib/offline-sync';
import { hasOfflineDeviceEncryption, initializeOfflineDevice, unlockOfflineDevice } from '../lib/offline-crypto';
import { createJanSahayakSyncTransport } from '../lib/offline-api-transport';
import { tr } from '../lib/i18n';

export default function OfflineStaffCache<T>({
  token, lang, role, value, restore, onUnlock, onSynced,
}: {
  token: string; lang: string; role: 'department' | 'officer';
  value: T; restore: (value: T) => void;
  onUnlock?: (context: { accountBinding: string; passphrase: string }) => void;
  onSynced?: () => void;
}) {
  const t = (key: string) => tr(lang, key);
  const [secret, Secret] = useState('');
  const [accountBinding, AccountBinding] = useState('');
  const [unlocked, Unlocked] = useState(false);
  const [message, Message] = useState('');
  const [busy, Busy] = useState(false);
  const latest = useRef(value);
  latest.current = value;

  useEffect(() => {
    let active = true;
    AccountBinding(''); Unlocked(false); Secret('');
    draftSlot(token).then(binding => { if (active) AccountBinding(binding); })
      .catch(() => { if (active) Message('Offline identity binding unavailable.'); });
    return () => { active = false; };
  }, [token]);

  useEffect(() => {
    if (!unlocked || !secret || !accountBinding || !navigator.onLine) return;
    const timer = window.setTimeout(() => {
      void saveOfflineSnapshot({
        accountBinding, role, resource: 'staff-queue-v1',
        value: latest.current, passphrase: secret, ttlMs: 48 * 60 * 60 * 1000,
      }).then(() => Message('Encrypted staff workspace updated on this device.'))
        .catch(() => Message('Could not update the encrypted offline workspace.'));
    }, 500);
    return () => window.clearTimeout(timer);
  }, [value, unlocked, secret, role, accountBinding]);

  async function unlockAndRestore() {
    if (secret.length < 12 || !accountBinding) return;
    Busy(true); Message('');
    try {
      if (await draftSlot(token) !== accountBinding) throw new Error('Offline account does not match the active session.');
      if (await hasOfflineDeviceEncryption()) await unlockOfflineDevice(secret);
      else await initializeOfflineDevice(secret);
      if (navigator.onLine) {
        // The parent workspace has already fetched the current server-authorized queue.
        await saveOfflineSnapshot({ accountBinding, role, resource: 'staff-queue-v1',
          value: latest.current, passphrase: secret, ttlMs: 48 * 60 * 60 * 1000 });
        Message('Current authorized worklist encrypted on this device.');
      } else {
        const snapshot = await readOfflineSnapshot<T>({
          accountBinding, role, resource: 'staff-queue-v1', passphrase: secret,
        });
        if (!snapshot) throw new Error('No offline worklist is available on this device yet.');
        if (snapshot.expired) { Message('This offline worklist has expired. Reconnect to fetch a fresh authorized worklist before using it.'); return; }
        restore(snapshot.value);
        Message('Encrypted offline worklist restored. Offline actions remain proposals.');
      }
      Unlocked(true);
      onUnlock?.({ accountBinding, passphrase: secret });
    } catch {
      Message('Could not unlock this offline worklist. Check the passphrase.');
    } finally { Busy(false); }
  }

  async function syncQueued() {
    if (!accountBinding || secret.length < 12) return;
    Busy(true); Message('');
    try {
      if (await draftSlot(token) !== accountBinding) throw new Error('Offline account does not match the active session.');
      const summary = await synchronizeOfflineOperations({
        accountBinding, passphrase: secret,
        transport: createJanSahayakSyncTransport(token), batchSize: 20,
      });
      Message(`${t('Sync finished')}: ${summary.acknowledged} ${t('acknowledged')}, ${summary.conflicts} ${t('conflicts')}, ${summary.rejected} ${t('rejected')}, ${summary.deferred} ${t('deferred')}.`);
      if (summary.acknowledged) onSynced?.();
    } catch {
      Message('Sync outcome is unknown. The same operation IDs will be retried safely.');
    } finally { Busy(false); }
  }

  return <details className="private-copy offline-staff-cache">
    <summary>{t('Encrypted offline staff worklist')}</summary>
    <p>{t('Save the currently authorized worklist and recently opened case details on this device. Offline actions remain proposals until the server rechecks permissions and case versions.')}</p>
    <label>{t('Device passphrase (12+ characters)')}
      <input type="password" autoComplete="new-password" maxLength={160} value={secret}
        onChange={event => Secret(event.target.value)} />
    </label>
    <button type="button" disabled={busy || secret.length < 12 || !accountBinding}
      onClick={() => void unlockAndRestore()}>{t('Unlock or restore offline worklist')}</button>
    {unlocked && <><p>{t('Automatic encrypted snapshot updates are enabled for this session.')}</p><button type="button" disabled={busy || !navigator.onLine} onClick={() => void syncQueued()}>{t('Synchronize queued offline work')}</button></>}
    <p role="status">{t(message)}</p>
  </details>;
}
