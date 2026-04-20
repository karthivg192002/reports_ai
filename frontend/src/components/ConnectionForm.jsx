import { useState } from 'react'
import toast from 'react-hot-toast'
import { Database, Loader2 } from 'lucide-react'
import { connectDB } from '../services/api'

const DB_DEFAULTS = {
  mysql:      { port: 3306 },
  postgresql: { port: 5432 },
  mssql:      { port: 1433 },
}

export default function ConnectionForm({ sessionId, onConnected }) {
  const [form, setForm] = useState({
    db_type:  'mysql',
    host:     'localhost',
    port:     3306,
    database: '',
    username: '',
    password: '',
  })
  const [loading, setLoading] = useState(false)
  const [result, setResult]   = useState(null)

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }))

  const handleDbTypeChange = (type) => {
    set('db_type', type)
    set('port', DB_DEFAULTS[type]?.port ?? 5432)
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!form.database || !form.username) {
      toast.error('Database name and username are required')
      return
    }
    setLoading(true)
    setResult(null)
    try {
      const data = await connectDB({ ...form, session_id: sessionId })
      setResult(data)
      onConnected()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Connection failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-xl mx-auto">
      <div className="card">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-9 h-9 bg-blue-600/20 rounded-lg flex items-center justify-center">
            <Database size={20} className="text-blue-400" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-white">Connect Database</h2>
            <p className="text-sm text-gray-500">Supports MySQL, PostgreSQL, SQL Server</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* DB Type */}
          <div>
            <label className="label">Database Type</label>
            <div className="flex gap-2">
              {Object.keys(DB_DEFAULTS).map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => handleDbTypeChange(t)}
                  className={`flex-1 py-2 text-sm font-medium rounded-lg border transition-colors ${
                    form.db_type === t
                      ? 'border-blue-500 bg-blue-600/20 text-blue-400'
                      : 'border-gray-700 bg-gray-800 text-gray-400 hover:border-gray-600'
                  }`}
                >
                  {t === 'postgresql' ? 'PostgreSQL' : t === 'mssql' ? 'SQL Server' : 'MySQL'}
                </button>
              ))}
            </div>
          </div>

          {/* Host + Port */}
          <div className="grid grid-cols-3 gap-3">
            <div className="col-span-2">
              <label className="label">Host</label>
              <input
                className="input"
                placeholder="localhost"
                value={form.host}
                onChange={(e) => set('host', e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label">Port</label>
              <input
                className="input"
                type="number"
                value={form.port}
                onChange={(e) => set('port', parseInt(e.target.value))}
                required
              />
            </div>
          </div>

          {/* Database */}
          <div>
            <label className="label">Database Name</label>
            <input
              className="input"
              placeholder="my_database"
              value={form.database}
              onChange={(e) => set('database', e.target.value)}
              required
            />
          </div>

          {/* Credentials */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Username</label>
              <input
                className="input"
                placeholder="root"
                value={form.username}
                onChange={(e) => set('username', e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label">Password</label>
              <input
                className="input"
                type="password"
                placeholder="••••••••"
                value={form.password}
                onChange={(e) => set('password', e.target.value)}
              />
            </div>
          </div>

          <button type="submit" className="btn-primary w-full" disabled={loading}>
            {loading ? (
              <span className="flex items-center justify-center gap-2">
                <Loader2 size={16} className="animate-spin" />
                Connecting & Indexing Schema…
              </span>
            ) : (
              'Connect & Index Schema'
            )}
          </button>
        </form>

        {/* Success info */}
        {result && (
          <div className="mt-5 p-4 bg-green-900/20 border border-green-800 rounded-lg">
            <p className="text-green-400 font-medium mb-2">Connected successfully</p>
            <p className="text-sm text-gray-400">
              {result.table_count} tables · {result.relationship_count} relationships
            </p>
            <div className="mt-2 flex flex-wrap gap-1">
              {result.tables?.map((t) => (
                <span key={t} className="badge bg-gray-800 text-gray-300">{t}</span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
