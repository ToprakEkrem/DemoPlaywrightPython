export const ZONE_TYPES = ['CTR', 'TMA', 'RESTRICTED', 'DANGER', 'PROHIBITED']

export const TYPE_COLORS = {
  CTR: '#2563eb',
  TMA: '#0891b2',
  RESTRICTED: '#dc2626',
  DANGER: '#ea580c',
  PROHIBITED: '#7c3aed',
}

export const STATUS_LABELS = {
  DRAFT: 'Draft',
  PUBLISHED: 'Published',
  PENDING_CHANGES: 'Pending changes',
}

export const formatAltitude = (ft) => (ft === 0 ? 'SFC' : `${ft.toLocaleString('en-US')} ft`)

export const formatLimits = (data) => `${formatAltitude(data.lower_ft)} – ${formatAltitude(data.upper_ft)}`

// The data a user works with: the draft if there is one, else the published version.
export const currentData = (zone) => zone.draft ?? zone.published

export const formatCoordinates = (coords) => coords.map(([lat, lon]) => `${lat}, ${lon}`).join('\n')

export function parseCoordinates(text) {
  const lines = text
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean)
  return lines.map((line, i) => {
    const parts = line.split(/[,;\s]+/).filter(Boolean)
    const nums = parts.map(Number)
    if (parts.length !== 2 || nums.some(Number.isNaN)) {
      throw new Error(`Line ${i + 1}: expected "latitude, longitude"`)
    }
    return nums
  })
}
