import { useEffect, useState } from 'react'
import { Lightbulb, ArrowRight, Loader2, TrendingUp } from 'lucide-react'
import { getRecommendations } from '../services/api'

const CHART_ICON = {
  bar:   '📊',
  line:  '📈',
  pie:   '🥧',
  table: '📋',
}

export default function Recommendations({ sessionId, onSelect }) {
  const [recs, setRecs]     = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getRecommendations(sessionId)
      .then((d) => setRecs(d.recommendations || []))
      .catch(() => setRecs([]))
      .finally(() => setLoading(false))
  }, [sessionId])

  if (loading) {
    return (
      <div className="flex items-center justify-center h-40 gap-2 text-gray-500">
        <Loader2 size={20} className="animate-spin" />
        Generating recommendations…
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 mb-2">
        <Lightbulb size={20} className="text-yellow-400" />
        <h2 className="text-lg font-semibold text-white">Suggested Reports</h2>
      </div>
      <p className="text-sm text-gray-500 -mt-2">
        Based on your database schema and query patterns.
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {recs.map((rec, i) => (
          <div
            key={i}
            className="card hover:border-blue-800 transition-colors cursor-pointer group"
            onClick={() => onSelect(rec.nl_query)}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex-1">
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-lg">{CHART_ICON[rec.chart_type] || '📋'}</span>
                  <h3 className="font-semibold text-white text-sm">{rec.title}</h3>
                  {rec.is_popular && (
                    <span className="badge bg-orange-900/40 text-orange-400 border border-orange-800">
                      <TrendingUp size={10} className="mr-1" />
                      Popular
                    </span>
                  )}
                </div>
                <p className="text-xs text-gray-500 mb-2">{rec.description}</p>
                <p className="text-xs text-blue-400 italic">"{rec.nl_query}"</p>
              </div>
              <ArrowRight
                size={16}
                className="text-gray-600 group-hover:text-blue-400 transition-colors shrink-0 mt-1"
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
