import { zodResolver } from '@hookform/resolvers/zod'
import { forwardRef, useId } from 'react'
import type { ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate } from 'react-router'
import { z } from 'zod'

import { Alert, applyApiError, Button, Field, Icon, Section } from '@auth-kit/react/ui'

import { RESULT_PATH, useClassify } from '../jobs'
import type { JobOffer, ResultState } from '../jobs'

// Mêmes limites que le backend (fakejob/jobs/schemas.py) : l'erreur s'affiche avant l'envoi
const optional = (max: number) => z.string().trim().max(max, 'Trop long.')

const schema = z.object({
  title: z.string().trim().min(1, 'Champ obligatoire.').max(200, 'Trop long.'),
  description: z
    .string()
    .trim()
    .min(20, 'Collez la description complète (20 caractères au moins).')
    .max(20_000, 'Trop long.'),
  company_name: optional(200),
  company_profile: optional(10_000),
  requirements: optional(10_000),
  benefits: optional(10_000),
  location: optional(200),
  salary_range: optional(100),
  employment_type: optional(50),
  contact_email: optional(254).refine((v) => !v || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v), 'Adresse email invalide.'),
  url: optional(2000).refine((v) => !v || /^https?:\/\/\S+$/i.test(v), 'Lien invalide (http:// ou https://).'),
  telecommuting: z.boolean(),
  has_company_logo: z.enum(['', 'yes', 'no']),
})

type FormValues = z.infer<typeof schema>
const FIELD_NAMES = Object.keys(schema.shape)

const DEFAULTS: FormValues = {
  title: '',
  description: '',
  company_name: '',
  company_profile: '',
  requirements: '',
  benefits: '',
  location: '',
  salary_range: '',
  employment_type: '',
  contact_email: '',
  url: '',
  telecommuting: false,
  has_company_logo: '',
}

const EMPLOYMENT_TYPES = ['Temps plein', 'Temps partiel', 'CDI', 'CDD', 'Stage', 'Freelance', 'Autre']

/** Champs vides retirés : le backend les traite comme absents. */
function toOffer(values: FormValues): JobOffer {
  const { has_company_logo, telecommuting, ...texts } = values
  const offer: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(texts)) if (value) offer[key] = value
  if (telecommuting) offer.telecommuting = true
  if (has_company_logo) offer.has_company_logo = has_company_logo === 'yes'
  return offer as JobOffer
}

export function AnalyzePage() {
  const navigate = useNavigate()
  const classify = useClassify()
  const form = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: DEFAULTS })
  const { errors, isSubmitting } = form.formState

  async function onSubmit(values: FormValues) {
    try {
      const result = await classify.mutateAsync(toOffer(values))
      const state: ResultState = { result, title: values.title, company: values.company_name || null }
      navigate(RESULT_PATH, { state })
    } catch (error) {
      applyApiError(error, form.setError, FIELD_NAMES)
    }
  }

  return (
    <div className="ak-scope ak-page">
      <div className="ak-page-header">
        <div>
          <h1 className="ak-page-title">Analyser une offre d’emploi</h1>
          <p className="ak-item-meta">
            Copiez le texte de l’annonce. Le titre et la description suffisent ; les autres champs affinent l’analyse.
          </p>
        </div>
      </div>

      <form onSubmit={form.handleSubmit(onSubmit)} noValidate>
        <Section title="L’offre" description="Tel qu’il apparaît sur le site ou dans le message reçu.">
          <div className="ak-stack">
            <Field label="Intitulé du poste" placeholder="Ex. : Assistant administratif à domicile" error={errors.title?.message} {...form.register('title')} />
            <TextArea
              label="Description"
              rows={10}
              placeholder="Collez ici le texte complet de l’offre…"
              error={errors.description?.message}
              {...form.register('description')}
            />
          </div>
        </Section>

        <details className="app-details">
          <summary>
            <Icon name="chevronRight" size={16} /> Plus d’informations (facultatif)
          </summary>
          <Section title="Entreprise et contact">
            <div className="app-form-grid">
              <Field label="Entreprise" error={errors.company_name?.message} {...form.register('company_name')} />
              <Field label="Lieu" error={errors.location?.message} {...form.register('location')} />
              <Field label="Salaire" placeholder="Ex. : 40 000 – 50 000 DA / mois" error={errors.salary_range?.message} {...form.register('salary_range')} />
              <SelectField label="Type de contrat" error={errors.employment_type?.message} {...form.register('employment_type')}>
                <option value="">Non précisé</option>
                {EMPLOYMENT_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {type}
                  </option>
                ))}
              </SelectField>
              <Field label="Email de contact" type="email" error={errors.contact_email?.message} {...form.register('contact_email')} />
              <Field label="Lien de l’annonce" type="url" placeholder="https://…" error={errors.url?.message} {...form.register('url')} />
              <SelectField label="Logo de l’entreprise sur l’annonce" {...form.register('has_company_logo')}>
                <option value="">Je ne sais pas</option>
                <option value="yes">Oui</option>
                <option value="no">Non</option>
              </SelectField>
              <label className="app-checkbox">
                <input type="checkbox" {...form.register('telecommuting')} /> Télétravail proposé
              </label>
            </div>
            <div className="ak-stack" style={{ marginTop: 16 }}>
              <TextArea label="Présentation de l’entreprise" rows={4} error={errors.company_profile?.message} {...form.register('company_profile')} />
              <TextArea label="Profil recherché" rows={4} error={errors.requirements?.message} {...form.register('requirements')} />
              <TextArea label="Avantages" rows={3} error={errors.benefits?.message} {...form.register('benefits')} />
            </div>
          </Section>
        </details>

        {errors.root?.message && <Alert>{errors.root.message}</Alert>}

        <div className="app-form-actions">
          <Button type="button" variant="secondary" onClick={() => form.reset(DEFAULTS)} disabled={isSubmitting}>
            Effacer
          </Button>
          <Button type="submit" icon="search" loading={isSubmitting}>
            Analyser l’offre
          </Button>
        </div>
      </form>
    </div>
  )
}

interface TextAreaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label: string
  error?: string
}

const TextArea = forwardRef<HTMLTextAreaElement, TextAreaProps>(function TextArea({ label, error, id, ...props }, ref) {
  const generatedId = useId()
  const inputId = id ?? props.name ?? generatedId
  return (
    <FieldShell label={label} error={error} inputId={inputId}>
      <textarea
        ref={ref}
        id={inputId}
        className="ak-input app-textarea"
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${inputId}-error` : undefined}
        {...props}
      />
    </FieldShell>
  )
})

interface SelectFieldProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string
  error?: string
  children: ReactNode
}

const SelectField = forwardRef<HTMLSelectElement, SelectFieldProps>(function SelectField(
  { label, error, id, children, ...props },
  ref,
) {
  const generatedId = useId()
  const inputId = id ?? props.name ?? generatedId
  return (
    <FieldShell label={label} error={error} inputId={inputId}>
      <select ref={ref} id={inputId} className="ak-select app-select" {...props}>
        {children}
      </select>
    </FieldShell>
  )
})

function FieldShell({ label, error, inputId, children }: { label: string; error?: string; inputId: string; children: ReactNode }) {
  return (
    <div className="ak-field">
      <div className="ak-label-row">
        <label htmlFor={inputId} className="ak-label">
          {label}
        </label>
      </div>
      {children}
      {error && (
        <p id={`${inputId}-error`} className="ak-error">
          <Icon name="alert" size={14} />
          {error}
        </p>
      )}
    </div>
  )
}
