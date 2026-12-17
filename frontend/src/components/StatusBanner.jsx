// Degraded mode (REQ-014, REQ-015): keep showing the last known data, read-only,
// tell the user how old it is, and offer a retry.
export default function StatusBanner({ outage, lastLoadedAt, loading, onRetry }) {
  if (!outage) return null
  const age = lastLoadedAt
    ? `Showing last known data from ${lastLoadedAt.toLocaleTimeString('en-GB')}.`
    : 'No data could be loaded.'
  return (
    <div className="banner degraded" role="alert" data-testid="status-banner" data-kind={outage.kind}>
      <strong>{outage.message}</strong> {age} Editing is disabled until the connection is restored.
      <button type="button" onClick={onRetry} disabled={loading} data-testid="retry-button">
        {loading ? 'Retrying…' : 'Retry'}
      </button>
    </div>
  )
}
