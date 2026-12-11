import { useState } from 'react'

import { errorMessage } from '../../client/errors'
import type { SecurityEvent, SecurityLevel } from '../../client/types'
import { useSecurityEvents } from '../../react/hooks'
import { Alert, Badge, Button, Spinner } from '../components'
import { useMessages } from '../context'
import { describeDevice } from '../devices'
import { Icon } from '../icons'

const PAGE_SIZE = 50
const LEVELS: SecurityLevel[] = ['info', 'warning', 'critical']
const LEVEL_TONES = { info: 'gray', warning: 'amber', critical: 'red' } as const

const dateFormat = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'short', timeStyle: 'medium' })

/** { role: { from: 'user', to: 'admin' }, count: 2 } -> ['role : user → admin', 'count : 2'] */
function describeDetails(details: SecurityEvent['details']): string[] {
  return Object.entries(details ?? {}).map(([key, value]) => {
    if (value && typeof value === 'object' && 'from' in value && 'to' in value) {
      return `${key} : ${String(value.from)} → ${String(value.to)}`
    }
    return `${key} : ${typeof value === 'object' ? JSON.stringify(value) : String(value)}`
  })
}

export function SecurityLogPage() {
  const messages = useMessages()
  const m = messages.securityLog
  const labels = messages.securityEvents
  const pager = messages.admin
  const [event, setEvent] = useState('')
  const [level, setLevel] = useState<SecurityLevel | ''>('')
  const [page, setPage] = useState(0)
  const { events, total, pageCount } = useSecurityEvents({
    event: event || undefined,
    level: level || undefined,
    page,
    pageSize: PAGE_SIZE,
  })

  return (
    <div className="ak-scope ak-page ak-page--wide">
      <div className="ak-page-header">
        <div>
          <h1 className="ak-page-title">{m.title}</h1>
          <p className="ak-item-meta">{m.count(total)}</p>
        </div>
        <div className="ak-row" style={{ flexWrap: 'wrap' }}>
          <select
            className="ak-select"
            value={event}
            onChange={(e) => {
              setEvent(e.target.value)
              setPage(0)
            }}
            aria-label={m.filterEvent}
          >
            <option value="">{m.allEvents}</option>
            {Object.entries(labels).map(([code, label]) => (
              <option key={code} value={code}>
                {label}
              </option>
            ))}
          </select>
          <select
            className="ak-select"
            value={level}
            onChange={(e) => {
              setLevel(e.target.value as SecurityLevel | '')
              setPage(0)
            }}
            aria-label={m.filterLevel}
          >
            <option value="">{m.allLevels}</option>
            {LEVELS.map((l) => (
              <option key={l} value={l}>
                {m.levels[l]}
              </option>
            ))}
          </select>
          <Button variant="secondary" size="sm" loading={events.isFetching} onClick={() => events.refetch()}>
            {m.refresh}
          </Button>
        </div>
      </div>

      {events.isError && (
        <div style={{ marginBottom: 16 }}>
          <Alert>{errorMessage(events.error)}</Alert>
        </div>
      )}

      <div className="ak-table-wrap">
        <table className="ak-table">
          <thead>
            <tr>
              <th>{m.columns.date}</th>
              <th>{m.columns.event}</th>
              <th>{m.columns.user}</th>
              <th>{m.columns.origin}</th>
              <th>{m.columns.details}</th>
            </tr>
          </thead>
          <tbody>
            {events.isPending && (
              <tr>
                <td colSpan={5} className="ak-empty">
                  <Spinner large />
                </td>
              </tr>
            )}
            {events.data?.items.map((e) => (
              <tr key={e.id}>
                <td className="ak-nowrap">{dateFormat.format(new Date(e.created_at))}</td>
                <td>
                  <div className="ak-item-title">{labels[e.event] ?? e.event}</div>
                  <Badge tone={LEVEL_TONES[e.level]}>{m.levels[e.level]}</Badge>
                </td>
                <td>
                  <div>{e.username ?? m.unknownUser}</div>
                  {e.actor_username && <div className="ak-item-meta">{m.by(e.actor_username)}</div>}
                </td>
                <td>
                  <div>{e.ip ?? '—'}</div>
                  {e.user_agent && (
                    <div className="ak-item-meta" title={e.user_agent}>
                      {describeDevice(e.user_agent).label}
                    </div>
                  )}
                </td>
                <td>
                  {describeDetails(e.details).map((line) => (
                    <div key={line} className="ak-item-meta">
                      {line}
                    </div>
                  ))}
                </td>
              </tr>
            ))}
            {events.data && events.data.items.length === 0 && (
              <tr>
                <td colSpan={5} className="ak-empty">
                  {m.empty}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="ak-pagination">
        <span>{pager.page(page + 1, pageCount)}</span>
        <div className="ak-row">
          <Button variant="secondary" size="sm" icon="chevronLeft" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
            {pager.previous}
          </Button>
          <Button variant="secondary" size="sm" disabled={page + 1 >= pageCount} onClick={() => setPage((p) => p + 1)}>
            {pager.next}
            <Icon name="chevronRight" size={15} />
          </Button>
        </div>
      </div>
    </div>
  )
}
