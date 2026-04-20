import { useState, useEffect, useRef } from 'react'
import toast from 'react-hot-toast'
import { Send, Loader2, ThumbsUp, ThumbsDown, Copy, Save } from 'lucide-react'
import { runQuery, submitFeedback, saveReport } from '../services/api'

const EXAMPLE_QUERIES = [
  'Show me top 10 customers by total orders',
  'What is the total revenue for each month this year?',
  'List all products with stock quantity below 20',
  'How many new users registered in the last 7 days?',
  'Show average order value by product category',
]

export default function QueryInput({
  sessionId,
  onResult,
  prefilled,
  onPrefilledConsumed,
}) {
  const [query, setQuery]     = useState('')
  const [loading, setLoading] = useState(false)
  const [sql, setSql]         = useState('')
  const [queryId, setQueryId] = useState(null)
  const [saveOpen, setSaveOpen] = useState(false)
  const [saveName, setSaveName] = useState('')
  const textareaRef = useRef(null)

  // Accept prefilled query from parent (recommendations click)
  useEffect(() => {
    if (prefilled) {
      setQuery(prefilled)
      onPrefilledConsumed?.()
      textareaRef.current?.focus()
    }
  }, [prefilled])

  const handleSubmit = async (e) => {
    e?.preventDefault()
    const q = query.trim()
    if (!q) return

    setLoading(true)
    setSql('')
    setQueryId(null)

    try {
      const result = await runQuery(q, sessionId)
      setSql(result.sql)
      setQueryId(result.query_id)
      onResult(result)
      toast.success(`${result.row_count} rows returned`)
    } catch (err) {
      const msg = err.response?.data?.detail || 'Query failed'
      toast.error(msg)
    } finally {
      setLoading(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      handleSubmit()
    }
  }

  const handleFeedback = async (value) => {
    if (!queryId) return
    await submitFeedback(queryId, value)
    toast.success(value === 1 ? 'Marked as helpful' : 'Feedback recorded')
  }

  const handleSave = async () => {
    if (!saveName.trim() || !sql) return
    await saveReport({
      name: saveName,
      nl_query: query,
      sql_query: sql,
      chart_type: 'table',
      session_id: sessionId,
    })
    toast.success('Report saved!')
    setSaveOpen(false)
    setSaveName('')
  }

  const copySql = () => {
    navigator.clipboard.writeText(sql)
    toast.success('SQL copied')
  }

  return (
    <div className="space-y-4">
      {/* Query box */}
      <div className="card">
        <label className="label text-base text-gray-300 mb-3 block">
          Ask a question about your data
        </label>
        <form onSubmit={handleSubmit}>
          <div className="relative">
            <textarea
              ref={textareaRef}
              className="input min-h-[80px] resize-none pr-12 text-base"
              placeholder="e.g. Show top 10 customers by total revenue"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={3}
            />
            <button
              type="submit"
              disabled={loading || !query.trim()}
              className="absolute right-3 bottom-3 w-9 h-9 flex items-center justify-center
                         bg-blue-600 hover:bg-blue-500 disabled:opacity-40 rounded-lg transition-colors"
            >
              {loading ? (
                <Loader2 size={16} className="animate-spin" />
              ) : (
                <Send size={16} />
              )}
            </button>
          </div>
          <p className="text-xs text-gray-600 mt-1">Ctrl+Enter to run</p>
        </form>

        {/* Example chips */}
        <div className="flex flex-wrap gap-2 mt-3">
          {EXAMPLE_QUERIES.map((ex) => (
            <button
              key={ex}
              className="text-xs px-2.5 py-1 rounded-full border border-gray-700
                         text-gray-400 hover:border-blue-600 hover:text-blue-400 transition-colors"
              onClick={() => setQuery(ex)}
            >
              {ex}
            </button>
          ))}
        </div>
      </div>

      {/* Generated SQL */}
      {sql && (
        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-semibold text-gray-400">Generated SQL</span>
            <div className="flex items-center gap-2">
              {/* Feedback */}
              {queryId && (
                <>
                  <button
                    title="Helpful"
                    onClick={() => handleFeedback(1)}
                    className="p-1.5 rounded hover:bg-gray-800 text-gray-500 hover:text-green-400 transition-colors"
                  >
                    <ThumbsUp size={14} />
                  </button>
                  <button
                    title="Not helpful"
                    onClick={() => handleFeedback(-1)}
                    className="p-1.5 rounded hover:bg-gray-800 text-gray-500 hover:text-red-400 transition-colors"
                  >
                    <ThumbsDown size={14} />
                  </button>
                </>
              )}
              <button
                title="Copy SQL"
                onClick={copySql}
                className="p-1.5 rounded hover:bg-gray-800 text-gray-500 hover:text-gray-300 transition-colors"
              >
                <Copy size={14} />
              </button>
              <button
                title="Save report"
                onClick={() => setSaveOpen(!saveOpen)}
                className="p-1.5 rounded hover:bg-gray-800 text-gray-500 hover:text-blue-400 transition-colors"
              >
                <Save size={14} />
              </button>
            </div>
          </div>

          <pre className="bg-gray-950 border border-gray-800 rounded-lg p-4 text-sm
                          text-green-400 font-mono overflow-x-auto whitespace-pre-wrap">
            {sql}
          </pre>

          {/* Save dialog */}
          {saveOpen && (
            <div className="mt-3 flex gap-2">
              <input
                className="input flex-1"
                placeholder="Report name…"
                value={saveName}
                onChange={(e) => setSaveName(e.target.value)}
              />
              <button className="btn-primary" onClick={handleSave}>Save</button>
              <button className="btn-secondary" onClick={() => setSaveOpen(false)}>Cancel</button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
