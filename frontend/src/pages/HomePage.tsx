import { Link } from 'react-router'

import { useAuth } from '@auth-kit/react/react'
import { Icon } from '@auth-kit/react/ui'
import type { IconName } from '@auth-kit/react/ui'

import { ANALYZE_PATH, CLASSIFY_PERMISSION } from '../jobs'

const STEPS: { icon: IconName; title: string; text: string }[] = [
  { icon: 'search', title: 'Collez une offre', text: 'Titre et description suffisent ; entreprise, salaire ou contact affinent l’analyse.' },
  { icon: 'sparkles', title: 'Analyse par IA', text: 'Un modèle de classification estime si l’offre ressemble à une offre réelle ou à une arnaque.' },
  { icon: 'shieldCheck', title: 'Résultat expliqué', text: 'Classe prédite, score de confiance et rappel : une offre « légitime » n’est jamais garantie sûre.' },
]

const SECURITY: { icon: IconName; title: string; text: string }[] = [
  { icon: 'mailCheck', title: 'Double authentification', text: 'Mot de passe, puis lien de confirmation par email indiquant l’heure, l’IP et le navigateur.' },
  { icon: 'users', title: 'Contrôle d’accès par rôle', text: 'Utilisateur : analyse des offres. Administrateur : comptes et journal de sécurité.' },
  { icon: 'laptop', title: 'Sessions par appareil', text: 'Chaque appareil a sa session, révocable à distance ; refresh token en cookie httpOnly.' },
  { icon: 'shieldAlert', title: 'Journal de sécurité', text: 'Connexions, refus, changements de mot de passe et actions des admins sont tracés.' },
]

export function HomePage() {
  const { status, user, paths, hasPermission, hasFeature } = useAuth()

  return (
    <div className="app-home">
      <section className="app-hero">
        <span className="app-eyebrow">
          <Icon name="shieldAlert" size={14} /> Détection d’offres d’emploi frauduleuses
        </span>
        <h1 className="app-hero-title">
          Cette offre d’emploi <span className="app-gradient-text">est-elle une arnaque ?</span>
        </h1>
        <p className="app-hero-text">
          Fausses offres, frais d’inscription, recrutement par messagerie : copiez le texte d’une annonce, notre modèle
          d’intelligence artificielle estime le risque de fraude.
        </p>
        <div className="app-hero-actions">
          {status === 'authenticated' && user ? (
            hasPermission(CLASSIFY_PERMISSION) && (
              <Link to={ANALYZE_PATH} className="ak-btn ak-btn--primary">
                <Icon name="search" size={17} /> Analyser une offre
              </Link>
            )
          ) : (
            <>
              <Link to={paths.login} className="ak-btn ak-btn--primary">
                Se connecter
              </Link>
              {hasFeature('register') && (
                <Link to={paths.register} className="ak-btn ak-btn--secondary">
                  Créer un compte
                </Link>
              )}
            </>
          )}
        </div>
        {status === 'authenticated' && user && (
          <p className="app-welcome">
            Connecté en tant que <strong>{user.username}</strong> · rôle {user.role}
          </p>
        )}
      </section>

      <section className="app-grid" aria-label="Comment ça marche">
        {STEPS.map((item) => (
          <Feature key={item.title} {...item} />
        ))}
      </section>

      <h2 className="app-section-title">Une application sécurisée</h2>
      <section className="app-grid app-grid--4" aria-label="Sécurité">
        {SECURITY.map((item) => (
          <Feature key={item.title} {...item} />
        ))}
      </section>
    </div>
  )
}

function Feature({ icon, title, text }: { icon: IconName; title: string; text: string }) {
  return (
    <article className="app-feature">
      <span className="app-feature-icon">
        <Icon name={icon} size={20} />
      </span>
      <h3>{title}</h3>
      <p>{text}</p>
    </article>
  )
}

export function NotFoundPage() {
  return (
    <div className="ak-scope ak-auth">
      <div className="ak-card ak-center">
        <p className="app-404">404</p>
        <h1 className="ak-title">Page introuvable</h1>
        <p className="ak-subtitle">Le lien est peut-être incomplet ou la page a été déplacée.</p>
        <div className="ak-body">
          <Link to="/" className="ak-btn ak-btn--secondary">
            <Icon name="arrowLeft" size={17} /> Retour à l’accueil
          </Link>
        </div>
      </div>
    </div>
  )
}
