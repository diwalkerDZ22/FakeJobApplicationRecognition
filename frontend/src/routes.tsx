import { Suspense } from 'react'
import type { ReactNode } from 'react'
import type { RouteObject } from 'react-router'

import { RequirePermission } from '@auth-kit/react/react'
import { AccessDenied, createAuthRoutes, FullPageSpinner } from '@auth-kit/react/ui'

import { ANALYZE_PATH, CLASSIFY_PERMISSION, RESULT_PATH } from './jobs'
import { Layout } from './Layout'
import { HomePage, NotFoundPage } from './pages/HomePage'
import { LazyAnalyzePage, LazyResultPage } from './pages/LazyPages'

function canClassify(page: ReactNode) {
  return (
    <RequirePermission permission={CLASSIFY_PERMISSION} loading={<FullPageSpinner />} fallback={<AccessDenied />}>
      <Suspense fallback={<FullPageSpinner />}>{page}</Suspense>
    </RequirePermission>
  )
}

/** Pages du kit (connexion, compte, administration, journal) + pages de l'application. */
export const routes: RouteObject[] = [
  {
    element: <Layout />,
    children: [
      { path: '/', element: <HomePage /> },
      ...createAuthRoutes(),
      { path: ANALYZE_PATH, element: canClassify(<LazyAnalyzePage />) },
      { path: RESULT_PATH, element: canClassify(<LazyResultPage />) },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
