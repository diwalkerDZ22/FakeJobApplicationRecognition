import { Link, NavLink, Outlet } from 'react-router'

import { ADMIN_PERMISSION, AUDIT_PERMISSION, useAuth } from '@auth-kit/react/react'
import { Avatar, Icon, ThemeToggle } from '@auth-kit/react/ui'

import { ANALYZE_PATH, CLASSIFY_PERMISSION } from './jobs'

function navClass({ isActive }: { isActive: boolean }) {
  return `app-nav-link${isActive ? ' is-active' : ''}`
}

export function Layout() {
  const { status, user, hasPermission, hasFeature, paths } = useAuth()
  const signedIn = status === 'authenticated'

  return (
    <div className="app-shell">
      <header className="app-header">
        <nav className="app-nav" aria-label="Navigation principale">
          <Link to="/" className="app-logo">
            <span className="ak-brand-mark">
              <Icon name="shieldAlert" size={17} />
            </span>
            <span className="app-logo-text">FakeJob Detector</span>
          </Link>

          <div className="app-nav-links">
            {signedIn && hasPermission(CLASSIFY_PERMISSION) && (
              <NavLink to={ANALYZE_PATH} className={navClass}>
                Analyser une offre
              </NavLink>
            )}
            {signedIn && hasPermission(ADMIN_PERMISSION) && hasFeature('admin') && (
              <NavLink to={paths.adminUsers} className={navClass}>
                Comptes
              </NavLink>
            )}
            {signedIn && hasPermission(AUDIT_PERMISSION) && hasFeature('audit') && (
              <NavLink to={paths.adminSecurity} className={navClass}>
                Journal
              </NavLink>
            )}
          </div>

          <div className="app-nav-end">
            <ThemeToggle />
            {signedIn && user ? (
              <NavLink to={paths.profile} className="app-account" title="Mon compte">
                <Avatar name={user.full_name || user.username} small />
                <span className="app-account-name">{user.full_name || user.username}</span>
              </NavLink>
            ) : status === 'anonymous' ? (
              <>
                <NavLink to={paths.login} className={navClass}>
                  Connexion
                </NavLink>
                {hasFeature('register') && (
                  <Link to={paths.register} className="ak-btn ak-btn--primary ak-btn--sm">
                    Créer un compte
                  </Link>
                )}
              </>
            ) : null}
          </div>
        </nav>
      </header>
      <main className="app-main">
        <Outlet />
      </main>
      <footer className="app-footer">
        FakeJob Detector · Mini-projet de sécurité logicielle · Université Abderrahmane Mira de Béjaïa
      </footer>
    </div>
  )
}
