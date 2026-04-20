import { useState } from 'react'
import toast from 'react-hot-toast'
import { Database, BarChart3, Lightbulb, BookOpen } from 'lucide-react'
import ConnectionForm from './components/ConnectionForm'
import QueryInput from './components/QueryInput'
import ResultsTable from './components/ResultsTable'
import ChartView from './components/ChartView'
import Recommendations from './components/Recommendations'
import SchemaViewer from './components/SchemaViewer'
import LLMStatusBadge from './components/LLMStatusBadge'

const SESSION_ID = 'default'

const TABS = [
  { id: 'query',    label: 'Query',        icon: BarChart3 },
  { id: 'schema',   label: 'Schema',       icon: Database },
  { id: 'recs',     label: 'Suggestions',  icon: Lightbulb },
  { id: 'saved',    label: 'Saved Reports', icon: BookOpen },
]

export default function App() {
  const [connected, setConnected]     = useState(false)
  const [activeTab, setActiveTab]     = useState('query')
  const [queryResult, setQueryResult] = useState(null)
  const [viewMode, setViewMode]       = useState('table') // 'table' | 'chart'

  const handleConnected = () => {
    setConnected(true)
    setActiveTab('query')
    toast.success('Database connected and schema indexed!')
  }

  const handleQueryResult = (result) => {
    setQueryResult(result)
    setViewMode('table')
  }

  const handleRecommendationClick = (nlQuery) => {
    setActiveTab('query')
    // QueryInput listens for this via a shared state lift
    setPrefilledQuery(nlQuery)
  }

  const [prefilledQuery, setPrefilledQuery] = useState('')

  return (
    <div className="min-h-screen flex flex-col">
      {/* ── Header ── */}
      <header className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
            <BarChart3 size={18} />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white">AI Reporting Engine</h1>
            <p className="text-xs text-gray-500">Self-hosted · Open-source LLM</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <LLMStatusBadge />
          {/* DB connection status */}
          <span className={`flex items-center gap-1.5 text-xs px-2 py-1 rounded-full border ${
            connected
              ? 'border-blue-800 bg-blue-900/30 text-blue-400'
              : 'border-gray-700 bg-gray-800/30 text-gray-500'
          }`}>
            <Database size={12} />
            {connected ? 'DB Connected' : 'No Connection'}
          </span>
        </div>
      </header>

      <div className="flex flex-1 overflow-hidden">
        {/* ── Sidebar ── */}
        <aside className="w-56 border-r border-gray-800 flex flex-col py-4 px-3 gap-1 shrink-0">
          {/* Connection section always visible */}
          <p className="text-xs text-gray-600 font-semibold uppercase tracking-wider px-2 mb-2">
            Database
          </p>
          <button
            className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors ${
              activeTab === 'connect'
                ? 'bg-blue-600/20 text-blue-400'
                : 'hover:bg-gray-800 text-gray-400'
            }`}
            onClick={() => setActiveTab('connect')}
          >
            <Database size={16} />
            Connect
          </button>

          {connected && (
            <>
              <div className="border-t border-gray-800 my-2" />
              <p className="text-xs text-gray-600 font-semibold uppercase tracking-wider px-2 mb-2">
                Reports
              </p>
              {TABS.map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors ${
                    activeTab === id
                      ? 'bg-blue-600/20 text-blue-400'
                      : 'hover:bg-gray-800 text-gray-400'
                  }`}
                  onClick={() => setActiveTab(id)}
                >
                  <Icon size={16} />
                  {label}
                </button>
              ))}
            </>
          )}
        </aside>

        {/* ── Main content ── */}
        <main className="flex-1 overflow-y-auto p-6">
          {activeTab === 'connect' && (
            <ConnectionForm sessionId={SESSION_ID} onConnected={handleConnected} />
          )}

          {activeTab === 'query' && connected && (
            <div className="space-y-6">
              <QueryInput
                sessionId={SESSION_ID}
                onResult={handleQueryResult}
                prefilled={prefilledQuery}
                onPrefilledConsumed={() => setPrefilledQuery('')}
              />
              {queryResult && (
                <div className="space-y-4">
                  {/* View toggle */}
                  <div className="flex items-center gap-2">
                    <button
                      className={`btn-secondary text-sm py-1 px-3 ${viewMode === 'table' ? 'ring-1 ring-blue-500' : ''}`}
                      onClick={() => setViewMode('table')}
                    >
                      Table
                    </button>
                    <button
                      className={`btn-secondary text-sm py-1 px-3 ${viewMode === 'chart' ? 'ring-1 ring-blue-500' : ''}`}
                      onClick={() => setViewMode('chart')}
                      disabled={!queryResult.chart_data?.labels}
                    >
                      Chart
                    </button>
                  </div>

                  {viewMode === 'table' ? (
                    <ResultsTable result={queryResult} sessionId={SESSION_ID} />
                  ) : (
                    <ChartView chartData={queryResult.chart_data} />
                  )}
                </div>
              )}
            </div>
          )}

          {activeTab === 'schema' && connected && (
            <SchemaViewer sessionId={SESSION_ID} />
          )}

          {activeTab === 'recs' && connected && (
            <Recommendations
              sessionId={SESSION_ID}
              onSelect={(q) => {
                setPrefilledQuery(q)
                setActiveTab('query')
              }}
            />
          )}

          {activeTab === 'saved' && connected && (
            <SavedReports
              onRun={(q) => {
                setPrefilledQuery(q)
                setActiveTab('query')
              }}
            />
          )}

          {!connected && activeTab !== 'connect' && (
            <div className="flex flex-col items-center justify-center h-80 gap-4 text-gray-600">
              <Database size={48} strokeWidth={1} />
              <p className="text-lg">Connect a database to get started</p>
              <button className="btn-primary" onClick={() => setActiveTab('connect')}>
                Connect Database
              </button>
            </div>
          )}
        </main>
      </div>
    </div>
  )
}

// Inline saved reports panel (kept small since it reuses existing components)
function SavedReports({ onRun }) {
  const [reports, setReports] = useState([])
  useEffect(() => {
    import('./services/api').then(({ getSavedReports }) =>
      getSavedReports().then((d) => setReports(d.reports || []))
    )
  }, [])

  if (!reports.length) {
    return (
      <div className="card text-center text-gray-500 py-12">
        No saved reports yet. Run a query and save it.
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <h2 className="text-lg font-semibold text-white">Saved Reports</h2>
      {reports.map((r) => (
        <div key={r.id} className="card flex items-center justify-between">
          <div>
            <p className="font-medium text-white">{r.name}</p>
            <p className="text-sm text-gray-400 mt-0.5">{r.nl_query}</p>
            <p className="text-xs text-gray-600 mt-1 font-mono">{r.sql_query.slice(0, 80)}…</p>
          </div>
          <button className="btn-primary text-sm shrink-0 ml-4" onClick={() => onRun(r.nl_query)}>
            Run
          </button>
        </div>
      ))}
    </div>
  )
}
