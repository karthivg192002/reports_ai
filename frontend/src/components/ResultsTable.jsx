import { useState } from 'react'
import { Download, FileText, FileSpreadsheet } from 'lucide-react'
import { exportResults } from '../services/api'

export default function ResultsTable({ result, sessionId }) {
  const { columns = [], rows = [], row_count = 0 } = result
  const [page, setPage] = useState(0)
  const PAGE_SIZE = 50

  const totalPages = Math.ceil(rows.length / PAGE_SIZE)
  const pageRows = rows.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)

  if (!rows.length) {
    return (
      <div className="card text-center text-gray-500 py-10">
        Query returned no results.
      </div>
    )
  }

  const formatCell = (val) => {
    if (val === null || val === undefined) return <span className="text-gray-600">NULL</span>
    if (typeof val === 'number') return <span className="font-mono text-blue-300">{val.toLocaleString()}</span>
    if (typeof val === 'boolean') return (
      <span className={`badge ${val ? 'bg-green-900 text-green-300' : 'bg-red-900 text-red-300'}`}>
        {String(val)}
      </span>
    )
    const str = String(val)
    // ISO date detection
    if (/^\d{4}-\d{2}-\d{2}/.test(str)) {
      return <span className="text-purple-300 font-mono text-xs">{str.slice(0, 19).replace('T', ' ')}</span>
    }
    return str
  }

  return (
    <div className="card">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-white">{row_count.toLocaleString()} rows</span>
          <span className="text-gray-600">·</span>
          <span className="text-sm text-gray-500">{columns.length} columns</span>
        </div>

        <div className="flex items-center gap-2">
          <button
            className="btn-secondary text-xs py-1 px-3 flex items-center gap-1.5"
            onClick={() => exportResults('csv', sessionId)}
          >
            <FileText size={13} />
            CSV
          </button>
          <button
            className="btn-secondary text-xs py-1 px-3 flex items-center gap-1.5"
            onClick={() => exportResults('excel', sessionId)}
          >
            <FileSpreadsheet size={13} />
            Excel
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-lg border border-gray-800">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-gray-800/60">
              {columns.map((col) => (
                <th
                  key={col}
                  className="px-4 py-2.5 text-left text-xs font-semibold text-gray-400
                             uppercase tracking-wider whitespace-nowrap border-b border-gray-800"
                >
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-800/50">
            {pageRows.map((row, ri) => (
              <tr key={ri} className="hover:bg-gray-800/30 transition-colors">
                {columns.map((col) => (
                  <td key={col} className="px-4 py-2 text-gray-300 whitespace-nowrap max-w-xs truncate">
                    {formatCell(row[col])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between mt-4">
          <span className="text-sm text-gray-500">
            Page {page + 1} of {totalPages}
          </span>
          <div className="flex gap-2">
            <button
              className="btn-secondary text-sm py-1"
              disabled={page === 0}
              onClick={() => setPage((p) => p - 1)}
            >
              Previous
            </button>
            <button
              className="btn-secondary text-sm py-1"
              disabled={page === totalPages - 1}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
