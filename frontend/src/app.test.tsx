// @vitest-environment happy-dom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it } from 'vitest'

import { createAuthClient } from '@auth-kit/react/client'
import type { AuthConfig, User } from '@auth-kit/react/client'
import { AuthProvider } from '@auth-kit/react/react'
import { AuthUIProvider, FR } from '@auth-kit/react/ui'

import type { Classification } from './jobs'
import { MESSAGES } from './messages'
import { routes } from './routes'

const CONFIG: AuthConfig = {
  features: ['admin', 'audit', 'devices', 'password_reset', 'register'],
  login_email_required: true,
  access_token_expire_seconds: 1800,
  login_link_expire_seconds: 900,
  password: { min_length: 8, max_bytes: 72, breach_check: false },
  username_pattern: '^[A-Za-z0-9_.-]{3,30}$',
}

const ALICE: User = {
  id: 1, username: 'alice', email: 'alice@example.com', full_name: null, is_verified: true,
  role: 'user', permissions: ['jobs:classify'],
}

const RESULT: Classification = {
  label: 'fraudulent', score: 0.82, confidence: 0.82, risk_level: 'high', reasons: ['Paiement demandé.'],
  model_version: 'aleatoire-v0', warning: 'Une offre classée légitime peut quand même être une arnaque.',
}

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

function renderAt(path: string, { user = ALICE as User | null, classify = () => json(200, RESULT) } = {}) {
  const sent: unknown[] = []
  const fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    if (url.endsWith('/auth/config')) return json(200, CONFIG)
    if (url.endsWith('/auth/refresh')) {
      return user ? json(200, { access_token: 't', token_type: 'bearer', expires_in: 1800 }) : json(401, { code: 'invalid_refresh_token', message: 'x' })
    }
    if (url.endsWith('/auth/me')) return json(200, user)
    if (url.endsWith('/jobs/classify')) {
      sent.push(JSON.parse(String(init?.body)))
      return classify()
    }
    return json(404, { code: 'not_found', message: 'Ressource introuvable.' })
  }
  const client = createAuthClient({ fetch: fetch as typeof globalThis.fetch, channelName: null })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <AuthProvider client={client}>
        <AuthUIProvider messages={MESSAGES}>
          <RouterProvider router={router} />
        </AuthUIProvider>
      </AuthProvider>
    </QueryClientProvider>,
  )
  return { sent, router }
}

afterEach(cleanup)

describe('analyse d’une offre', () => {
  it('valide le formulaire avant d’appeler le backend', async () => {
    const { sent } = renderAt('/analyse')
    fireEvent.click(await screen.findByRole('button', { name: 'Analyser l’offre' }))
    expect(await screen.findByText('Champ obligatoire.')).toBeTruthy()
    expect(sent).toHaveLength(0)
  })

  it('envoie l’offre puis affiche la classe, la confiance et l’avertissement', async () => {
    const { sent, router } = renderAt('/analyse')
    fireEvent.change(await screen.findByLabelText('Intitulé du poste'), { target: { value: 'Agent de saisie' } })
    fireEvent.change(screen.getByLabelText('Description'), {
      target: { value: 'Travail à domicile, 500 € par jour, frais d’inscription de 50 € à payer.' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Analyser l’offre' }))

    expect(await screen.findByText('Offre probablement frauduleuse')).toBeTruthy()
    expect(router.state.location.pathname).toBe('/analyse/resultat')
    expect(screen.getAllByText('82 %')).toHaveLength(2)
    expect(screen.getByText('Risque élevé')).toBeTruthy()
    expect(screen.getByText(RESULT.warning)).toBeTruthy()
    expect(screen.getByText('Paiement demandé.')).toBeTruthy()
    // Champs vides non envoyés
    expect(sent).toEqual([{
      title: 'Agent de saisie',
      description: 'Travail à domicile, 500 € par jour, frais d’inscription de 50 € à payer.',
    }])
  })

  it('affiche les erreurs du backend sous les champs', async () => {
    renderAt('/analyse', {
      classify: () => json(422, { code: 'validation_error', message: 'Certaines données sont invalides.', fields: { title: 'Trop long.' } }),
    })
    fireEvent.change(await screen.findByLabelText('Intitulé du poste'), { target: { value: 'Poste' } })
    fireEvent.change(screen.getByLabelText('Description'), { target: { value: 'Une description suffisamment longue.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Analyser l’offre' }))
    expect(await screen.findByText('Trop long.')).toBeTruthy()
  })

  it('la page de résultat sans analyse renvoie au formulaire', async () => {
    const { router } = renderAt('/analyse/resultat')
    expect(await screen.findByRole('button', { name: 'Analyser l’offre' })).toBeTruthy()
    expect(router.state.location.pathname).toBe('/analyse')
  })
})

describe('contrôle d’accès', () => {
  it('un rôle sans jobs:classify ne voit pas le formulaire', async () => {
    renderAt('/analyse', { user: { ...ALICE, permissions: [] } })
    expect(await screen.findByText(FR.admin.deniedTitle)).toBeTruthy()
  })

  it('sans session, renvoie vers la connexion', async () => {
    const { router } = renderAt('/analyse', { user: null })
    expect(await screen.findByRole('button', { name: FR.login.submit })).toBeTruthy()
    expect(router.state.location.pathname).toBe('/login')
  })

  it('le menu montre Comptes et Journal à l’administrateur seulement', async () => {
    renderAt('/', { user: { ...ALICE, role: 'admin', permissions: ['jobs:classify', 'users:manage', 'security:read'] } })
    expect(await screen.findByRole('link', { name: 'Journal' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Comptes' })).toBeTruthy()
    cleanup()
    renderAt('/')
    expect(await screen.findAllByRole('link', { name: /Analyser une offre/ })).toHaveLength(2)
    expect(screen.queryByRole('link', { name: 'Journal' })).toBeNull()
  })
})
