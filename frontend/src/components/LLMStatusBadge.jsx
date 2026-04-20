import { useState, useEffect, useCallback } from 'react'
import { Cpu, WifiOff, RefreshCw, ChevronDown, ChevronUp, CheckCircle2, XCircle } from 'lucide-react'
import { getLLMStatus } from '../services/api'

const POLL_INTERVAL = 30_000 // re-probe every 30s

export default function LLMStatusBadge() {
  const [status, setStatus]     = useState(null)
  const [expanded, setExpanded] = useState(false)
  const [refreshing, setRefreshing] = useState(false)

  const fetchStatus = useCallback(async (showSpinner = false) => {
    if (showSpinner) setRefreshing(true)
    try {
      const data = await getLLMStatus()
      setStatus(data)
    } catch {
      setStatus(null)
    } finally {
      if (showSpinner) setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    fetchStatus()
    const id = setInterval(fetchStatus, POLL_INTERVAL)
    return () => clearInterval(id)
  }, [fetchStatus])

  if (!status) {
    return (
      <span className="flex items-center gap-1.5 text-xs px-2 py-1 rounded-full border border-gray-700 bg-gray-800/30 text-gray-500">
        <WifiOff size={12} />
        LLM · unavailable
      </span>
    )
  }

  const isOk = status.available
  const activeLabel = status.active
    ? status.active.replace('llama-cpp · ', '').replace('ollama · ', '').replace('external · ', '')
    : 'none'

  const providerTypeLabel = status.active
    ? status.active.split(' · ')[0]
    : '—'

  return (
    <div className="relative">
      {/* ── Badge button ── */}
      <button
        onClick={() => setExpanded((v) => !v)}
        className={`flex items-center gap-1.5 text-xs px-2 py-1 rounded-full border transition-colors ${
          isOk
            ? 'border-green-800 bg-green-900/30 text-green-400 hover:bg-green-900/50'
            : 'border-red-800 bg-red-900/30 text-red-400 hover:bg-red-900/50'
        }`}
      >
        <Cpu size={12} />
        <span className="capitalize">{providerTypeLabel}</span>
        <span className="opacity-60">·</span>
        <span className="max-w-[120px] truncate">{activeLabel}</span>
        {expanded ? <ChevronUp size={10} /> : <ChevronDown size={10} />}
      </button>

      {/* ── Dropdown panel ── */}
      {expanded && (
        <div className="absolute right-0 top-full mt-2 w-72 bg-gray-900 border border-gray-700 rounded-xl shadow-xl z-50 p-3">
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider">LLM Providers</p>
            <button
              onClick={() => fetchStatus(true)}
              disabled={refreshing}
              className="text-gray-500 hover:text-gray-300 transition-colors"
              title="Re-probe all providers"
            >
              <RefreshCw size={12} className={refreshing ? 'animate-spin' : ''} />
            </button>
          </div>

          <div className="space-y-2">
            {status.providers.map((p) => (
              <div
                key={p.name}
                className={`flex items-center justify-between px-3 py-2 rounded-lg border text-xs ${
                  p.is_active
                    ? 'border-green-800 bg-green-900/20'
                    : p.healthy
                    ? 'border-gray-700 bg-gray-800/50'
                    : 'border-gray-800 bg-gray-900/50 opacity-60'
                }`}
              >
                <div className="flex items-center gap-2 min-w-0">
                  {p.healthy
                    ? <CheckCircle2 size={12} className="text-green-400 shrink-0" />
                    : <XCircle size={12} className="text-red-500 shrink-0" />
                  }
                  <span className="truncate text-gray-300">{p.name}</span>
                </div>
                <div className="flex items-center gap-1.5 shrink-0 ml-2">
                  {p.is_active && (
                    <span className="text-green-400 font-medium">active</span>
                  )}
                  <span className="text-gray-600">#{p.priority + 1}</span>
                </div>
              </div>
            ))}
          </div>

          <p className="text-xs text-gray-600 mt-3 leading-relaxed">
            Providers are tried in priority order. The first healthy one is used.
            Failover is automatic.
          </p>
        </div>
      )}
    </div>
  )
}
