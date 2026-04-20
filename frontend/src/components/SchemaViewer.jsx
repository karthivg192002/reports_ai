import { useEffect, useState } from 'react'
import { Database, Key, Link, ChevronDown, ChevronRight, Loader2 } from 'lucide-react'
import { getSchema } from '../services/api'

const TYPE_COLOR = {
  INT:       'text-blue-400',
  BIGINT:    'text-blue-400',
  VARCHAR:   'text-green-400',
  TEXT:      'text-green-400',
  DATETIME:  'text-purple-400',
  TIMESTAMP: 'text-purple-400',
  DATE:      'text-purple-400',
  DECIMAL:   'text-yellow-400',
  FLOAT:     'text-yellow-400',
  BOOLEAN:   'text-orange-400',
  TINYINT:   'text-orange-400',
}

function typeColor(typeStr) {
  const upper = typeStr.toUpperCase()
  for (const [k, v] of Object.entries(TYPE_COLOR)) {
    if (upper.includes(k)) return v
  }
  return 'text-gray-400'
}

function TableCard({ name, info }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="card cursor-pointer select-none" onClick={() => setOpen(!open)}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          {open ? <ChevronDown size={14} className="text-gray-500" /> : <ChevronRight size={14} className="text-gray-500" />}
          <Database size={15} className="text-blue-400" />
          <span className="font-mono font-semibold text-white">{name}</span>
          <span className="badge bg-gray-800 text-gray-400 ml-1">
            {info.columns?.length} cols
          </span>
        </div>
        <span className="text-xs text-gray-600">
          {info.row_count >= 0 ? `${info.row_count?.toLocaleString()} rows` : ''}
        </span>
      </div>

      {open && (
        <div className="mt-4 overflow-x-auto" onClick={(e) => e.stopPropagation()}>
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left border-b border-gray-800">
                <th className="pb-2 pr-4 text-gray-500 font-medium">Column</th>
                <th className="pb-2 pr-4 text-gray-500 font-medium">Type</th>
                <th className="pb-2 text-gray-500 font-medium">Flags</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/40">
              {info.columns?.map((col) => (
                <tr key={col.name} className="hover:bg-gray-800/30">
                  <td className="py-1.5 pr-4 font-mono text-gray-200">{col.name}</td>
                  <td className={`py-1.5 pr-4 font-mono ${typeColor(col.type)}`}>{col.type}</td>
                  <td className="py-1.5 flex items-center gap-1.5">
                    {info.primary_keys?.includes(col.name) && (
                      <span className="badge bg-yellow-900/40 text-yellow-400 border border-yellow-800">
                        <Key size={9} className="mr-0.5" />PK
                      </span>
                    )}
                    {!col.nullable && (
                      <span className="badge bg-gray-800 text-gray-500">NOT NULL</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

export default function SchemaViewer({ sessionId }) {
  const [schema, setSchema]   = useState(null)
  const [loading, setLoading] = useState(true)
  const [search, setSearch]   = useState('')

  useEffect(() => {
    getSchema(sessionId)
      .then(setSchema)
      .catch(() => setSchema(null))
      .finally(() => setLoading(false))
  }, [sessionId])

  if (loading) {
    return (
      <div className="flex items-center justify-center h-40 gap-2 text-gray-500">
        <Loader2 size={20} className="animate-spin" />
        Loading schema…
      </div>
    )
  }

  if (!schema) {
    return <div className="card text-center text-gray-500 py-10">Failed to load schema.</div>
  }

  const filteredTables = Object.entries(schema.tables).filter(([name]) =>
    name.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-white">
          Schema · {Object.keys(schema.tables).length} tables
        </h2>
        <input
          className="input w-52 text-sm"
          placeholder="Search tables…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {/* Relationships */}
      {schema.relationships?.length > 0 && (
        <div className="card">
          <div className="flex items-center gap-2 mb-3">
            <Link size={15} className="text-blue-400" />
            <span className="text-sm font-semibold text-gray-300">
              Foreign Keys ({schema.relationships.length})
            </span>
          </div>
          <div className="flex flex-wrap gap-2">
            {schema.relationships.map((rel, i) => (
              <span key={i} className="text-xs font-mono bg-gray-800 px-2 py-1 rounded text-gray-400">
                {rel.from_table}.{rel.from_columns?.join(',')}
                <span className="text-blue-500 mx-1">→</span>
                {rel.to_table}.{rel.to_columns?.join(',')}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Tables */}
      <div className="space-y-2">
        {filteredTables.map(([name, info]) => (
          <TableCard key={name} name={name} info={info} />
        ))}
      </div>
    </div>
  )
}
