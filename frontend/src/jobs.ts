/** Analyse des offres : types (générés depuis l'OpenAPI du backend), permission, appel à l'API. */
import { useMutation } from '@tanstack/react-query'

import { useAuthClient } from '@auth-kit/react/react'

import type { components } from './api.gen'

export type JobOffer = components['schemas']['JobOfferIn']
export type Classification = components['schemas']['ClassificationOut']

/** Permission jobs:classify (fakejob/roles.py). */
export const CLASSIFY_PERMISSION = 'jobs:classify'

export const ANALYZE_PATH = '/analyse'
export const RESULT_PATH = '/analyse/resultat'

/** Ce que la page de résultat reçoit (état de navigation). */
export interface ResultState {
  result: Classification
  title: string
  company: string | null
}

export function isResultState(value: unknown): value is ResultState {
  return typeof value === 'object' && value !== null && 'result' in value && 'title' in value
}

export function useClassify() {
  const client = useAuthClient()
  // client.request ajoute l'access token et rafraîchit la session si besoin
  return useMutation({
    mutationFn: (offer: JobOffer) => client.request<Classification>('/jobs/classify', { method: 'POST', json: offer }),
  })
}

export const LABELS = { legit: 'Offre probablement légitime', fraudulent: 'Offre probablement frauduleuse' } as const
export const RISKS = { low: 'Risque faible', medium: 'Risque moyen', high: 'Risque élevé' } as const

export function percent(value: number): string {
  return `${Math.round(value * 100)} %`
}
