import { MapContainer, Polygon, TileLayer, Tooltip } from 'react-leaflet'
import { TYPE_COLORS } from '../format.js'

// Published geometry is drawn solid, draft geometry dashed (REQ-013).
// Every shape gets stable CSS classes so tests can check what is drawn.
export default function ZoneMap({ zones, showDrafts, selectedId, onSelect }) {
  const shapes = []
  for (const zone of zones) {
    const selected = zone.id === selectedId
    if (zone.published) shapes.push({ zone, data: zone.published, kind: 'published', selected })
    if (showDrafts && zone.draft) shapes.push({ zone, data: zone.draft, kind: 'draft', selected })
  }

  return (
    <div className="map-wrap" data-testid="zone-map">
      <MapContainer center={[50.75, 4.7]} zoom={8} className="map">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {shapes.map(({ zone, data, kind, selected }) => (
          <Polygon
            key={`${zone.id}-${kind}-${zone.revision}-${selected}`}
            positions={data.coordinates}
            eventHandlers={{ click: () => onSelect(zone.id) }}
            // className must be a creation option: pathOptions is applied later via setStyle.
            className={`zone-shape zone-${kind} zone-shape-${zone.id}`}
            pathOptions={{
              color: TYPE_COLORS[data.type],
              weight: selected ? 4 : 2,
              dashArray: kind === 'draft' ? '6 6' : null,
              fillOpacity: kind === 'draft' ? 0.05 : 0.15,
            }}
          >
            <Tooltip sticky>
              {data.name} ({kind})
            </Tooltip>
          </Polygon>
        ))}
      </MapContainer>
      <p className="legend muted small">Solid outline: published · Dashed outline: draft</p>
    </div>
  )
}
