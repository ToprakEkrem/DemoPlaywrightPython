import { useState } from 'react'
import { ZONE_TYPES, formatCoordinates, parseCoordinates } from '../format.js'

const EMPTY = { name: '', type: 'CTR', lower_ft: 0, upper_ft: 1000, coordinates: [] }

export default function ZoneForm({ title, submitLabel, initial = EMPTY, readOnly, onSubmit, onCancel }) {
  const [name, setName] = useState(initial.name)
  const [type, setType] = useState(initial.type)
  const [lower, setLower] = useState(String(initial.lower_ft))
  const [upper, setUpper] = useState(String(initial.upper_ft))
  const [coords, setCoords] = useState(formatCoordinates(initial.coordinates))
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setError(null)
    let coordinates
    try {
      coordinates = parseCoordinates(coords)
    } catch (err) {
      setError(err.message)
      return
    }
    setBusy(true)
    try {
      await onSubmit({ name, type, lower_ft: Number(lower), upper_ft: Number(upper), coordinates })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="zone-form" onSubmit={submit} aria-label={title}>
      <h2>{title}</h2>
      <label>
        Name
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label>
        Type
        <select value={type} onChange={(e) => setType(e.target.value)}>
          {ZONE_TYPES.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
      </label>
      <div className="row">
        <label>
          Lower limit (ft)
          <input type="number" value={lower} onChange={(e) => setLower(e.target.value)} />
        </label>
        <label>
          Upper limit (ft)
          <input type="number" value={upper} onChange={(e) => setUpper(e.target.value)} />
        </label>
      </div>
      <label>
        Coordinates (one "lat, lon" per line, last point = first point)
        <textarea rows={7} value={coords} onChange={(e) => setCoords(e.target.value)} />
      </label>
      {error && (
        <p className="error" role="alert" data-testid="form-error">
          {error}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="primary" disabled={busy || readOnly}>
          {submitLabel}
        </button>
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}
