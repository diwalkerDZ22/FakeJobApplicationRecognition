import { Link, Navigate, useLocation } from 'react-router'

import { Alert, Badge, Icon, Section } from '@auth-kit/react/ui'

import { ANALYZE_PATH, isResultState, LABELS, percent, RISKS } from '../jobs'

const RISK_TONES = { low: 'green', medium: 'amber', high: 'red' } as const

/** Résultat d'une analyse : reçu de la page du formulaire (état de navigation, rien n'est stocké). */
export function ResultPage() {
  const { state } = useLocation()
  // Page rechargée ou ouverte directement : pas de résultat à montrer
  if (!isResultState(state)) return <Navigate to={ANALYZE_PATH} replace />

  const { result, title, company } = state
  const fraudulent = result.label === 'fraudulent'

  return (
    <div className="ak-scope ak-page">
      <div className="ak-page-header">
        <div>
          <h1 className="ak-page-title">Résultat de l’analyse</h1>
          <p className="ak-item-meta">
            {title}
            {company && ` · ${company}`}
          </p>
        </div>
      </div>

      <div className={`app-verdict app-verdict--${result.label}`} role="status">
        <span className="app-verdict-icon">
          <Icon name={fraudulent ? 'shieldAlert' : 'shieldCheck'} size={28} />
        </span>
        <div>
          <p className="app-verdict-label">Classe prédite</p>
          <h2 className="app-verdict-title">{LABELS[result.label]}</h2>
          <Badge tone={RISK_TONES[result.risk_level]}>{RISKS[result.risk_level]}</Badge>
        </div>
      </div>

      <Section title="Scores">
        <dl className="app-scores">
          <div>
            <dt>Confiance dans la prédiction</dt>
            <dd>{percent(result.confidence)}</dd>
          </div>
          <div>
            <dt>Probabilité de fraude</dt>
            <dd>{percent(result.score)}</dd>
          </div>
        </dl>
        <div
          className="app-meter"
          role="meter"
          aria-label="Probabilité de fraude"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(result.score * 100)}
        >
          <span className={`app-meter-fill app-meter-fill--${result.risk_level}`} style={{ width: percent(result.score).replace(' ', '') }} />
        </div>
        <div className="app-meter-scale" aria-hidden="true">
          <span>Légitime</span>
          <span>Frauduleuse</span>
        </div>
      </Section>

      {result.reasons.length > 0 && (
        <Section title="Éléments relevés">
          <ul className="app-reasons">
            {result.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </Section>
      )}

      <Alert tone="warning">
        <strong>Attention. </strong>
        {result.warning}
      </Alert>

      <div className="app-form-actions">
        <span className="ak-item-meta">Modèle : {result.model_version}</span>
        <Link to={ANALYZE_PATH} className="ak-btn ak-btn--primary">
          <Icon name="search" size={17} /> Analyser une autre offre
        </Link>
      </div>
    </div>
  )
}
