'use client';
import {GuidedCall} from './guided-call';
import {vault} from '../public/pwa/vault.js';
import {OfflineTransfer,type DeviceDraft} from './offline-transfer';
import CitizenContact from './citizen-contact';
import {citizenStatus} from './case-presentation';
import CitizenUpdates from './citizen-updates';
import {useState,useEffect,useRef} from 'react';
import {ApiError,ClientInputError,type Draft,type Fields,type Category,type Case} from '../lib/api';
import {tr} from '../lib/i18n';
import {EmptyState,Skeleton} from './service-ui';
import {WorkspaceFrame,useWorkspaceController,Panel,ResultDetails,downloadReceipt,downloadResolution,empty,type WorkspaceProps,type Lifecycle} from './workspace-shared';
import CitizenConversation from './citizen-conversation';
import {usePwa} from './pwa-provider';
import OfflineCitizenCache from './offline-citizen-cache';
import {encryptOfflineValue} from '../lib/offline-crypto';
import {enqueueOfflineOperation,listOfflineOperations} from '../lib/offline-queue';
import {AssistedConsent,CommunityIncidents,SiteEvidence} from './civic-access';
import {SiteLocation} from './site-location';
import VoiceInput from './voice-input';
import {CitizenAssistant,CitizenProgress} from './agent-experience';
import {CaseFacts,CaseHistory} from './case-presentation';
export default function CitizenWorkspace(props:WorkspaceProps){
 const {token,lang,w,logout}=props;
 const {online,lowData}=usePwa();
 useEffect(()=>{const phone=process.env.NEXT_PUBLIC_E¶»§q«^