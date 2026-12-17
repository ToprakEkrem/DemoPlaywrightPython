import { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import Login from './components/Login.jsx'
import StatusBanner from './components/StatusBanner.jsx'
import ZoneTable from './components/ZoneTable.jsx'
import ZoneMap from './components/ZoneMap.jsx'
import ZoneDetail from './components/ZoneDetail.jsx'
import ZoneForm from './components/ZoneForm.jsx'

const SESSION_KEY = 'azm-session'

function loadSession() {
  try {
    return JSON.parse(sessionStorage.getItem(SESSION_KEY))
  } catch {
    return null
  }
}

export default function App() {
  const [session, setSession] = useState(loadSession)
  const [zones, setZones] = useState([])
  const [lastLoadedAt, setLastLoadedAt] = useState(null)
  const [outage, setOutage] = useState(null) // ApiError when the backend is unavailable
  const [loading, setLoading] = useState(false)
  const [selectedId, setSelectedId] = useState(null)
  const [mode, setMode] = useState('view') // 'view' | 'create' | 'edit'
  const [typeFilter, setTypeFilter] = useState('')
  const [notice, setNotice] = useState(null)

  const token = session?.token
  const role = session?.user.role
  const readOnly = Boolean(outage)

  const logout = useCallback(() => {
    if (token) api.logout(token).catch(() => {})
    sessionStorage.removeItem(SESSION_KEY)
    setSession(null)
    setZones([])
    setSelectedId(null)
    setMode('view')
    setOutage(null)
    setNotice(null)
  }, [token])

  // Central error handling: outages switch the UI to degraded (read-only) mode.
  const handleError = useCallback(
    (err) => {
      if (err.kind === 'auth') logout()
      else if (err.isOutage) setOutage(err)
      throw err
    },
    [logout],
  )

  const loadZones = useCallback(async () => {
    if (!token) return
    setLoading(true)
    try {
      const data = await api.zones(token)
      setZones(data)
      setLastLoadedAt(new Date())
      setOutage(null)
    } catch (err) {
      try {
        handleError(err)
      } catch {
        /* already shown in the banner */
      }
    } finally {
      setLoading(false)
    }
  }, [token, handleError])

  useEffect(() => {
    loadZones()
  }, [loadZones])

  const onLogin = (data) => {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(data))
    setSession(data)
  }

  // Runs a write action, refreshes the list and shows a confirmation message.
  const run = async (action, message) => {
    setNotice(null)
    let result
    try {
      result = await action()
    } catch (err) {
      handleError(err)
    }
    await loadZones()
    setNotice(typeof message === 'function' ? message(result) : message)
    return result
  }

  if (!session) return <Login onLogin={onLogin} />

  const selected = zones.find((z) => z.id === selectedId) ?? null
  const visibleZones = typeFilter
    ? zones.filter((z) => (z.draft ?? z.published).type === typeFilter)
    : zones

  return (
    <div className="app">
      <header className="topbar">
        <h1>Airspace Zone Manager</h1>
        <div className="user">
          <span data-testid="current-user">{session.user.display_name}</span>
          <span className={`role-badge role-${role}`} data-testid="current-role">
            {role}
          </span>
          <button type="button" className="link" onClick={logout}>
            Log out
          </button>
        </div>
      </header>

      <StatusBanner outage={outage} lastLoadedAt={lastLoadedAt} loading={loading} onRetry={loadZones} />
      {notice && (
        <div className="notice" role="status" data-testid="notice">
          {notice}
        </div>
      )}

      <main className="layout">
        <section className="panel list-panel">
          <ZoneTable
            zones={visibleZones}
            selectedId={selectedId}
            typeFilter={typeFilter}
            onFilter={setTypeFilter}
            onSelect={(id) => {
              setSelectedId(id)
              setMode('view')
            }}
            onRefresh={loadZones}
            canCreate={role === 'editor'}
            readOnly={readOnly}
            onCreate={() => {
              setSelectedId(null)
              setMode('create')
              setNotice(null)
            }}
          />
        </section>

        <section className="panel map-panel">
          <ZoneMap
            zones={visibleZones}
            showDrafts={role !== 'viewer'}
            selectedId={selectedId}
            onSelect={(id) => {
              setSelectedId(id)
              setMode('view')
            }}
          />
        </section>

        <aside className="panel detail-panel">
          {mode === 'create' && (
            <ZoneForm
              title="New zone"
              submitLabel="Create zone"
              readOnly={readOnly}
              onCancel={() => setMode('view')}
              onSubmit={async (data) => {
                const zone = await run(() => api.createZone(token, data), (z) => `Zone ${z.id} created as draft.`)
                setSelectedId(zone.id)
                setMode('view')
              }}
            />
          )}
          {mode === 'edit' && selected && (
            <ZoneForm
              title={`Edit ${selected.id}`}
              submitLabel="Save draft"
              initial={selected.draft ?? selected.published}
              readOnly={readOnly}
              onCancel={() => setMode('view')}
              onSubmit={async (data) => {
                await run(() => api.updateDraft(token, selected.id, data, selected.revision), 'Draft saved.')
                setMode('view')
              }}
            />
          )}
          {mode === 'view' && selected && (
            <ZoneDetail
              key={selected.id}
              zone={selected}
              role={role}
              token={token}
              readOnly={readOnly}
              onEdit={() => {
                setMode('edit')
                setNotice(null)
              }}
              onPublish={() =>
                run(
                  () => api.publish(token, selected.id, selected.revision),
                  (z) => `Zone ${z.id} published as version ${z.version}.`,
                )
              }
              onDiscard={async () => {
                const result = await run(() => api.discard(token, selected.id, selected.revision), 'Draft discarded.')
                if (result === null) setSelectedId(null)
              }}
            />
          )}
          {mode === 'view' && !selected && (
            <p className="empty" data-testid="detail-empty">
              Select a zone in the list or on the map.
            </p>
          )}
        </aside>
      </main>
    </div>
  )
}
