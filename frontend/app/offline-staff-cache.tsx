'use client';

import { useEffect, useRef, useState } from 'react';
import { draftSlot } from '../lib/private-draft';
import { readOfflineSnapshot, saveOfflineSnapshot } from '../lib/offline-snapshots';
import { synchronizeOfflineOperations } from '../lib/offline-sync';
import { hasOfflineDeviceEncryption, initializeOfflineDevice, unlockOfflineDevice } from '../lib/offline-crypto';
import { createJanSahayakSyncTransport } from '../lib/offline-api-transport';
import { tr } from '../lib/i18n';
import { saveOfflineSnapshot } from '../lib/offline-snapshots';

export default function OfflineStaffCache<T>({
  token, lang, role, value, restore, onUnlock, onSynced, onServerSnapshot,
}: {
  token: string; lang: string; role: 'department' | 'officer';
  value: T; restore: (value: T) => void;
  onUnlock?: (context: { accountBinding: string; passphrase: string }) => void;
  onSynced?: () => void;
  onServerSnapshot?: (rows: T) => void;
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
    draftSlot(token).then(binding => { if (active) AccountBinding(binding); })
      .catch(() => { if (active) Message('Offline identity binding unavailable.'); });
    return () => { active = false; };
  }, [token]);

  useEffect(() => {
    if (!unlocked || !secret || !accountBinding) return;
    const timer = window.setTimeout(() => {
      void saveOfflineSnapshot({
        accountBinding, role, resource: 'staff-queue-v1',
        value: latest.current, passphrase: secret, ttlMs: 48 * 60 * 60 * 1000,
      }).then(() => Message('Encrypted staff worklist updated on this device.'))
        .catch(() => Message('Could not update the encrypted offline worklist.'));
    }, 500);
    return () => window.clearTimeout(timer);
  }, [value, unlocked, secret, role, accountBinding]);

  async function unlockAndRestore() {
    if (secret.length < 12 || !accountBinding) return;
    Busy(true); Message('');
    try {
      if (await hasOfflineDeviceEncryption()) await unlockOfflineDevice(secret);
      else await initializeOfflineDevice(secret);
      if (navigator.onLine) {
        const response = await fetch((process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000/api/v1') + '/offline/snapshot?limit=100', {
          headers: { Authorization: 'Bearer ' + token, Accept: 'application/json' },
          credentials: 'omit', cache: 'no-store', redirect: 'error',
        });
        if (!response.ok) throw new Error('Could not refresh the authorized staff snapshot.');
        const server = await response.json() as { role: 'department' | 'officer'; server_time: string; grievances: T };
        if (server.role !== role || !Array.isArray(server.grievances)) throw new Error('Unexpected staff snapshot role.');
        await saveOfflineSnapshot({ accountBinding, role, resource: 'staff-queue-v1',
          value: server.grievances, passphrase: secret, serverVersion: server.server_time,
          ttlMs: 48 * 60 * 60 * 1000 });
        restore(server.grievances);
        onServerSnapshot?.(server.grievances);
        Message('Authorized server worklist refreshed and encrypted on this device.');
      } else {
        const snapshot = await readOfflineSnapshot<T>({
          accountBinding, role, resource: 'staff-queue-v1', passphrase: secret,
        });
        if (!snapshot) throw new Error('No offline worklist is available on this device yet.');
        restore(snapshot.value);
        Message(snapshot.expired
          ? 'Restored an expired snapshot. Reconnect to refresh authorization before acting.'
          : 'Encrypted offline worklist restored. Offline actions remain proposals.');
      }
      setUnlocked(true);
      onUnlock?.({ accountBinding, passphrase: secret });
    } catch {
      Message('Could not unlock this offline worklist. Check the passphrase.');
    } finally { Busy(false); }
  }


  async function syncQueued() {
    if (!accountBinding || secret.length < 12) return;
    Busy(true); Message('');
    try {
      const summary = await synchronizeOfflineOperations({
        accountBinding, passphrase: secret,
        transport: createJanSahayakSyncTransport(token), batchSize: 20,
      });
      Message('Sync finished: ' + summary.acknowledged + ' acknowledged, ' + summary.conflicts + ' conflicts, ' + summary.rejected + ' rejected, ' + summary.deferred + ' deferred.');
      if (summary.acknowledged) { onSynced?.(); if (navigator.onLine) { const response = await fetch((process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000/api/v1') + '/offline/snapshot?limit=100', { headers: { Authorization: 'Bearer ' + token, Accept: 'application/json' }, credentials: 'omit', cache: 'no-store', redirect: 'error' }); if (response.ok) { const server = await response.json() as { grievances: T; server_time: string; role: string }; if (server.role === role && Array.isArray(server.grievances)) { await saveOfflineSnapshot({ accountBinding, role, resource: 'staff-queue-v1', value: server.grievances, passphrase: secret, serverVersion: server.server_time, ttlMs: 48 * 60 * 60 * 1000 }); restore(server.grievances); onServerSnapshot?.(server.grievances); } } } }
    } catch {
      Message('Sync outcome is unknown. The same operation IDs will be retried safely.');
    } finally { Busy(false); }
  }

  return <details className="private-copy offline-staff-cache">
    <summary>{t('Encrypted offline staff worklist')}</summary>
    <p>{t('Save only the currently authorized worklist on this device. Offline actions remain proposals until the server rechecks permissions and case versions.')}</p>
    <label>{t('Device passphrase (12+ characters)')}
      <input type="password" autoComplete="new-password" maxLength={160} value={secret}
        onChange={event => Secret(event.target.value)} />
    </label>
    <button type="button" disabled={busy || secret.length < 12 || !accountBinding}
      onClick={() => void unlockAndRestore()}>{t('Unlock or restore offline worklist')}</button>
    {unlocked && <><p>{t('Automatic encrypted snapshot updates are enabled for this session.')}</p><button type="button" disabled={busy} onClick={() => void syncQueued()}>{t('Synchronize queued offline work')}</button></>}
    <p role="status">{t(message)}</p>
  </details>;
}
