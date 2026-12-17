import { STATUS_LABELS, ZONE_TYPES, currentData, formatLimits } from '../format.js'

export default function ZoneTable({
  zones,
  selectedId,
  typeFilter,
  onFilter,
  onSelect,
  onRefresh,
  canCreate,
  readOnly,
  onCreate,
}) {
  return (
    <>
      <div className="toolbar">
        <label>
          Type
          <select value={typeFilter} onChange={(e) => onFilter(e.target.value)}>
            <option value="">All types</option>
            {ZONE_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </label>
        <button type="button" onClick={onRefresh}>
          Refresh
        </button>
        {canCreate && (
          <button type="button" className="primary" onClick={onCreate} disabled={readOnly}>
            New zone
          </button>
        )}
      </div>
      <p className="muted small" data-testid="zone-count">
        {zones.length} {zones.length === 1 ? 'zone' : 'zones'}
      </p>
      <table className="zones" data-testid="zone-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Name</th>
            <th>Type</th>
            <th>Vertical limits</th>
            <th>Ver.</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {zones.map((zone) => {
            const data = currentData(zone)
            return (
              <tr
                key={zone.id}
                data-testid={`zone-row-${zone.id}`}
                aria-selected={zone.id === selectedId}
                className={zone.id === selectedId ? 'selected' : ''}
                onClick={() => onSelect(zone.id)}
              >
                <td>{zone.id}</td>
                <td className="name">{data.name}</td>
                <td>{data.type}</td>
                <td className="limits">{formatLimits(data)}</td>
                <td className="version">{zone.version || '–'}</td>
                <td>
                  <span className={`status status-${zone.status.toLowerCase()}`}>{STATUS_LABELS[zone.status]}</span>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </>
  )
}
