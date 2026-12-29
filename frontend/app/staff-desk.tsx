'use client';
import {DepartmentCommunityActivities} from './civic-access';
import { useEffect, useState, useRef } from 'react';
import { tr } from '../lib/i18n';
import { ApiError } from '../lib/api';
import {
  WorkspaceFrame,
  useWorkspaceController,
  type WorkspaceProps,
  type Lifecycle,
} from './workspace-shared';
import StaffQueue, { emptyFilter, type Filter, type CaseRow } from './staff-queue';
import Team, { type Officer } from './team';
import CaseActions, { type Detail } from './case-actions';
import SupportRequests from './support-requests';
import { SiteEvidence, JurisdictionTransfers, CommunityVerificationDesk } from './civic-access';
import OfflineStaffCache from './offline-staff-cache';
import { usePwa } from './pwa-provider';
import { encryptOfflineValue } from '../lib/offline-crypto';
import { enqueueOfflineOperation } from '../lib/offline-queue';

export default function StaffDesk({ department, ...props }: WorkspaceProps & { department: boolean }) {
  const { lang, token, logout } = props;
  const { online } = usePwa();
  const controller = useWorkspaceController(props, 'queue');
  const { api, run, show, change, InitialLoaded, initialLoaded } = controller;
  const [cases, setCases] = useState<CaseRow[]>([]),
    [filter, setFilter] = useState(emptyFilter);
  const detailPanel=useRef<HTMLDivElement>(null);
  const [selected, select] = useState<Detail | null>(null);
  const [officerNote, setOfficerNote] = useState('');
  const [officerNoteBusy, setOfficerNoteBusy] = useState(false);
  const [coordinationDraft,setCoordinationDraft] = useState<{caseId:string;version:number;departmentId:string;justification:string;requiredAction:string}|null>(null);
  const [cachedDetails, setCachedDetails] = useState<Record<string, Detail>>({});
  useEffect(()=>{
    if(!selected)return;
    detailPanel.current?.focus({preventScroll:true});
    detailPanel.current?.scrollIntoView({block:'start'});
  },[selected]);
  const [compatible, setCompatible] = useState(fal...[truncated]