import { apiClient } from './client';
import * as T from '../types';
import type { User } from '../types/auth';

export const authApi = {
  register: (data: { username: string; password: string }) =>
    apiClient.post<User>('/auth/register', data),
  login: (formData: FormData) =>
    apiClient.post<User>('/auth/token', formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    }),
  me: () =>
    apiClient.get<User>('/auth/me').then((r) => r.data),
  logout: () =>
    apiClient.post('/auth/logout'),
};

export const forcesApi = {
  getStartingOptions: () =>
    apiClient.get<T.StartingOptionsResponse>('/forces/starting-options').then((r) => r.data),
  createForce: (data: T.ForceCreate) =>
    apiClient.post<T.ForceResponse>('/forces/', data).then((r) => r.data),
  getMyForces: () =>
    apiClient.get<T.ForceResponse[]>('/forces/me').then((r) => r.data),
  getForce: (id: string) =>
    apiClient.get<T.ForceResponse>(`/forces/${id}`).then((r) => r.data),
  assignPilot: (forceId: string, data: T.AssignPilotRequest) =>
    apiClient.post<T.ForceResponse>(`/forces/${forceId}/assign-pilot`, data).then((r) => r.data),
  deleteForce: (forceId: string) =>
    apiClient.delete(`/forces/${forceId}`).then((r) => r.data),
  exportRecordSheet: (forceId: string) =>
    apiClient.get(`/forces/${forceId}/export`, { responseType: 'blob' }).then((r) => r.data),
};

export const pilotsApi = {
  getPilot: (id: string) =>
    apiClient.get<T.NamedPilot>(`/pilots/${id}`).then((r) => r.data),
  upgradePilot: (id: string, request: T.PilotUpgradeRequest) =>
    apiClient.post<T.NamedPilot>(`/pilots/${id}/upgrade`, request).then((r) => r.data),
  resetPilot: (id: string) =>
    apiClient.post<T.NamedPilot>(`/pilots/${id}/reset`).then((r) => r.data),
  healPilot: (forceId: string, pilotId: string, woundsToHeal = 1) =>
    apiClient
      .post<T.ForceResponse>(
        `/pilots/${pilotId}/heal`,
        { wounds_to_heal: woundsToHeal },
        { params: { force_id: forceId } }
      )
      .then((r) => r.data),
  hirePilot: (
    forceId: string,
    payload: { name: string; pilot_type: T.PilotType; gunnery: number; piloting: number }
  ) =>
    apiClient
      .post<T.ForceResponse>('/pilots/hire', payload, { params: { force_id: forceId } })
      .then((r) => r.data),
  dismissPilot: (pilotId: string) =>
    apiClient.delete<T.ForceResponse>(`/pilots/${pilotId}`).then((r) => r.data),
};

export const contractsApi = {
  getAvailableContracts: (params?: {
    force_id?: string;
    employer?: string;
    location_hot_spot?: string;
    tag?: string;
  }) =>
    apiClient.get<T.ContractResponse[]>('/contracts/available', { params }).then((r) => r.data),

  getActiveContract: (forceId: string) =>
    apiClient
      .get<T.SignedContractResponse | null>('/contracts/active', { params: { force_id: forceId } })
      .then((r) => r.data),

  getContractHistory: (forceId: string) =>
    apiClient
      .get<T.SignedContractResponse[]>('/contracts/history', { params: { force_id: forceId } })
      .then((r) => r.data),

  negotiateContract: (
    contractId: string,
    forceId: string,
    offer: { scale: number; requested_terms: T.ContractTerms }
  ) =>
    apiClient
      .post<T.ContractResponse>(`/contracts/${contractId}/negotiate`, offer, {
        params: { force_id: forceId },
      })
      .then((r) => r.data),

  signContract: (
    contractId: string,
    forceId: string,
    payload?: { scale: number; negotiated_terms?: T.ContractTerms }
  ) =>
    apiClient
      .post<T.SignedContractResponse>(`/contracts/${contractId}/sign`, payload ?? { scale: 1 }, {
        params: { force_id: forceId },
      })
      .then((r) => r.data),

  completeSignedContract: (
    signedContractId: string,
    forceId: string,
    payload: { outcome: 'VICTORY' | 'DEFEAT' }
  ) =>
    apiClient
      .post<T.SignedContractResponse>(`/contracts/signed/${signedContractId}/complete`, payload, {
        params: { force_id: forceId },
      })
      .then((r) => r.data),

  payTransport: (signedContractId: string, forceId: string, roundTrip = false) =>
    apiClient
      .post<T.SignedContractResponse>(
        `/contracts/signed/${signedContractId}/pay-transport`,
        { round_trip: roundTrip },
        { params: { force_id: forceId } }
      )
      .then((r) => r.data),

  collectMonthlyPay: (signedContractId: string, forceId: string) =>
    apiClient
      .post<T.SignedContractResponse>(
        `/contracts/signed/${signedContractId}/collect-monthly-pay`,
        {},
        { params: { force_id: forceId } }
      )
      .then((r) => r.data),

  generateContract: (payload?: {
    employer?: string;
    target_faction?: string;
    location_hot_spot?: string;
  }) =>
    apiClient.post<T.ContractResponse>('/generator/contract', payload ?? {}).then((r) => r.data),

  breachContract: (signedContractId: string, forceId: string) =>
    apiClient
      .post<T.SignedContractResponse>(
        `/contracts/signed/${signedContractId}/breach`,
        {},
        { params: { force_id: forceId } }
      )
      .then((r) => r.data),
};

export const tracksApi = {
  getLogs: (forceId: string, params?: { category?: 'COMBAT' | 'NON_COMBAT'; contract_id?: string }) =>
    apiClient
      .get<T.TrackLogResponse[]>('/tracks/logs', {
        params: { force_id: forceId, ...params },
      })
      .then((r) => r.data),

  completeTrack: (
    trackId: string,
    forceId: string,
    earnedSp: number,
    payload: T.TrackCompletionRequest
  ) =>
    apiClient
      .post(`/tracks/${trackId}/complete`, payload, {
        params: { force_id: forceId, earned_sp: earnedSp },
      })
      .then((r) => r.data),
};

export const logisticsApi = {
  repairUnit: (forceId: string, unitId: string) =>
    apiClient
      .post<T.ForceResponse>('/logistics/repair', { unit_id: unitId }, { params: { force_id: forceId } })
      .then((r) => r.data),

  rearmUnit: (
    forceId: string,
    payload: { unit_id: string; tons_standard: number; tons_advanced?: number; is_alpha_strike?: boolean }
  ) =>
    apiClient
      .post<T.ForceResponse>('/logistics/rearm', payload, { params: { force_id: forceId } })
      .then((r) => r.data),

  resolveSalvage: (
    forceId: string,
    items: Array<{
      chassis: string;
      model: string;
      tonnage: number;
      weight_class: T.WeightClass;
      bv2: number;
      is_clan_tech?: boolean;
      action: 'SELL_FOR_SP' | 'BUY_TO_FORCE';
    }>
  ) =>
    apiClient
      .post<T.ForceResponse>('/logistics/salvage', { items }, { params: { force_id: forceId } })
      .then((r) => r.data),

  ransomUnit: (
    forceId: string,
    payload: {
      chassis: string;
      model: string;
      tonnage: number;
      weight_class: T.WeightClass;
      bv2: number;
      is_clan_tech?: boolean;
    }
  ) =>
    apiClient
      .post<T.ForceResponse>('/logistics/ransom', payload, { params: { force_id: forceId } })
      .then((r) => r.data),

  scrapUnit: (forceId: string, unitId: string) =>
    apiClient
      .post<T.ForceResponse>('/logistics/scrap', { unit_id: unitId }, { params: { force_id: forceId } })
      .then((r) => r.data),
};