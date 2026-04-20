import axios from 'axios'

const BASE = '/api'

const http = axios.create({
  baseURL: BASE,
  timeout: 120_000,
})

// ─── DB Connection ────────────────────────────────────────────────────────────

export const connectDB = (payload) =>
  http.post('/connect-db', payload).then((r) => r.data)

export const getSchema = (sessionId = 'default') =>
  http.get('/schema', { params: { session_id: sessionId } }).then((r) => r.data)

// ─── Query ────────────────────────────────────────────────────────────────────

export const runQuery = (nlQuery, sessionId = 'default', maxRows = 1000) =>
  http
    .post('/query', { nl_query: nlQuery, session_id: sessionId, max_rows: maxRows })
    .then((r) => r.data)

// ─── Recommendations ──────────────────────────────────────────────────────────

export const getRecommendations = (sessionId = 'default') =>
  http.get('/recommendations', { params: { session_id: sessionId } }).then((r) => r.data)

// ─── Feedback ─────────────────────────────────────────────────────────────────

export const submitFeedback = (queryId, feedback) =>
  http.post('/feedback', { query_id: queryId, feedback }).then((r) => r.data)

// ─── Saved Reports ────────────────────────────────────────────────────────────

export const saveReport = (payload) =>
  http.post('/save-report', payload).then((r) => r.data)

export const getSavedReports = () =>
  http.get('/saved-reports').then((r) => r.data)

// ─── Export ───────────────────────────────────────────────────────────────────

export const exportResults = (fmt = 'csv', sessionId = 'default') => {
  const url = `${BASE}/export/${fmt}?session_id=${sessionId}`
  window.open(url, '_blank')
}

// ─── Health ───────────────────────────────────────────────────────────────────

export const getHealth = () =>
  http.get('/health').then((r) => r.data)

export const getLLMStatus = () =>
  http.get('/llm-status').then((r) => r.data)
