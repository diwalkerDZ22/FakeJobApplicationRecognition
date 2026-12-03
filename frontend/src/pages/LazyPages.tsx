/** Pages chargées à la demande, comme celles du kit : le formulaire ne pèse pas sur le premier chargement. */
import { lazy } from 'react'

export const LazyAnalyzePage = lazy(() => import('./AnalyzePage').then((m) => ({ default: m.AnalyzePage })))
export const LazyResultPage = lazy(() => import('./ResultPage').then((m) => ({ default: m.ResultPage })))
