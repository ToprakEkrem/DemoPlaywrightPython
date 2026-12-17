import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { STATUS_LABELS, formatAltitude } from '../format.js'

const FIELDS = [
  ['name', 'Name', (d) => d.name],
  ['type', 'Type', (d) => d.type],
  ['lower_ft', 'Lower limit', (d) => formatAltitude(d.lower_ft)],
  ['upper_ft', 'Upper limit', (d) => formatAltitude(d.upper_ft)],
  ['coordinates', 'Polygon points', (d) => `${d.coordinates.length} points`],
]

const sameValue = (a, b) => JSON.stringify(a) === JSON.stringify(b)

export default function ZoneDetail({ zone, role, token, readOnly, onEdit, onPublish, onDiscard }) {
  const [history, setHistory] = useState([])
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let cancelled = false
    api
      .history(token, zone.id)
      .then((h) => !cancelled && setHistory(h))
      .catch(() => !cancelled && setHistory([]))
    return () => {
      cancelled = true
    }
  }, [token, zone.id, zone.version])

  const act = async (fn) => {
    setBusy(true)
    setError(null)
    try {
      await fn()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const { published, draft } = zone
  const compare = published && draft
  const disabled = readOnly || busy

  return (
    <div className="detail" data-testid="zone-detail">
      <h2 data-testid="detail-name">{(draft ?? published).name}</h2>
      <p className="muted">
        {zone.id} ·{' '}
        <span className={`status status-${zone.status.toLowerCase()}`} data-testid="detail-status">
          {STATUS_LABELS[zone.status]}
        </span>{' '}
        · <span data-testid="detail-version">{zone.version ? `Version ${zone.version}` : 'Not yet published'}</span>
      </p>

      <table className="fields" data-testid="detail-fields">
        <thead>
          <tr>
            <th>Field</th>
            {published && <th>Published (v{zone.version})</th>}
            {draft && <th>Draft</th>}
          </tr>
        </thead>
        <tbody>
          {FIELDS.map(([key, label, show]) => {
            const changed = compare && !sameValue(published[key], draft[key])
            return (
              <tr key={key} className={changed ? 'changed' : ''} data-testid={`field-${key}`} data-changed={changed}>
                <th>{label}</th>
                {published && <td>{show(published)}</td>}
                {draft && <td>{show(draft)}</td>}
              </tr>
            )
          })}
        </tbody>
      </table>

      {draft && (
        <p className="muted small" data-testid="draft-info">
          Draft last changed by {draft.updated_by} at {draft.updated_at}
        </p>
      )}

      <div className="actions">
        {role === 'editor' && (
          <>
            <button type="button" onClick={onEdit} disabled={disabled}>
              Edit
            </button>
            {draft && (
              <button type="button" className="danger" onClick={() => act(onDiscard)} disabled={disabled}>
                Discard draft
              </button>
            )}
          </>
        )}
        {role === 'approver' && draft && (
          <button type="button" className="primary" onClick={() => act(onPublish)} disabled={disabled}>
            Publish
          </button>
        )}
      </div>
      {error && (
        <p className="error" role="alert" data-testid="action-error">
          {error}
        </p>
      )}

      <h3>Version history</h3>
      {history.length === 0 ? (
        <p className="muted small">No published versions yet.</p>
      ) : (
        <ol className="history" data-testid="history">
          {[...history].reverse().map((h) => (
            <li key={h.version} data-testid="history-entry">
              <strong>v{h.version}</strong> published by {h.published_by} at {h.published_at} (edited by{' '}
              {h.edited_by})
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
