import { useState } from 'react'
import {
  BarChart, Bar, LineChart, Line, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'

const COLORS = [
  '#3b82f6', '#10b981', '#f59e0b', '#ef4444',
  '#8b5cf6', '#06b6d4', '#f97316', '#84cc16',
]

const CHART_TYPES = ['bar', 'line', 'pie']

export default function ChartView({ chartData }) {
  const [chartType, setChartType] = useState('bar')

  if (!chartData || !chartData.labels || !chartData.datasets?.length) {
    return (
      <div className="card text-center text-gray-500 py-10">
        Not enough numeric columns to render a chart.
        Switch to Table view.
      </div>
    )
  }

  const { labels, datasets } = chartData

  // Recharts expects array of objects with keys for each dataset
  const data = labels.map((label, i) => {
    const entry = { name: label }
    datasets.forEach((ds) => {
      entry[ds.label] = ds.data[i] ?? 0
    })
    return entry
  })

  // Pie only makes sense for single dataset
  const pieData = labels.map((label, i) => ({
    name: label,
    value: datasets[0]?.data[i] ?? 0,
  }))

  const chartProps = {
    data,
    margin: { top: 10, right: 20, left: 0, bottom: 60 },
  }

  const commonAxis = {
    xAxis: (
      <XAxis
        dataKey="name"
        tick={{ fill: '#9ca3af', fontSize: 11 }}
        angle={-30}
        textAnchor="end"
        interval={0}
      />
    ),
    yAxis: <YAxis tick={{ fill: '#9ca3af', fontSize: 11 }} />,
    grid: <CartesianGrid strokeDasharray="3 3" stroke="#374151" />,
    tooltip: (
      <Tooltip
        contentStyle={{ background: '#111827', border: '1px solid #374151', borderRadius: 8 }}
        labelStyle={{ color: '#e5e7eb' }}
        itemStyle={{ color: '#93c5fd' }}
      />
    ),
    legend: <Legend wrapperStyle={{ color: '#9ca3af', fontSize: 12 }} />,
  }

  return (
    <div className="card">
      {/* Chart type selector */}
      <div className="flex items-center gap-2 mb-5">
        <span className="text-sm text-gray-500 mr-1">Chart type:</span>
        {CHART_TYPES.map((t) => (
          <button
            key={t}
            onClick={() => setChartType(t)}
            className={`px-3 py-1 text-sm rounded-lg border transition-colors capitalize ${
              chartType === t
                ? 'border-blue-500 bg-blue-600/20 text-blue-400'
                : 'border-gray-700 bg-gray-800 text-gray-400 hover:border-gray-600'
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      <ResponsiveContainer width="100%" height={380}>
        {chartType === 'bar' ? (
          <BarChart {...chartProps}>
            {commonAxis.grid}
            {commonAxis.xAxis}
            {commonAxis.yAxis}
            {commonAxis.tooltip}
            {commonAxis.legend}
            {datasets.map((ds, i) => (
              <Bar key={ds.label} dataKey={ds.label} fill={COLORS[i % COLORS.length]} radius={[4, 4, 0, 0]} />
            ))}
          </BarChart>
        ) : chartType === 'line' ? (
          <LineChart {...chartProps}>
            {commonAxis.grid}
            {commonAxis.xAxis}
            {commonAxis.yAxis}
            {commonAxis.tooltip}
            {commonAxis.legend}
            {datasets.map((ds, i) => (
              <Line
                key={ds.label}
                type="monotone"
                dataKey={ds.label}
                stroke={COLORS[i % COLORS.length]}
                strokeWidth={2}
                dot={{ r: 3 }}
                activeDot={{ r: 5 }}
              />
            ))}
          </LineChart>
        ) : (
          <PieChart>
            <Pie
              data={pieData}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              outerRadius={140}
              label={({ name, percent }) =>
                `${name} ${(percent * 100).toFixed(1)}%`
              }
              labelLine={false}
            >
              {pieData.map((_, i) => (
                <Cell key={i} fill={COLORS[i % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{ background: '#111827', border: '1px solid #374151', borderRadius: 8 }}
              itemStyle={{ color: '#93c5fd' }}
            />
            <Legend wrapperStyle={{ color: '#9ca3af', fontSize: 12 }} />
          </PieChart>
        )}
      </ResponsiveContainer>
    </div>
  )
}
