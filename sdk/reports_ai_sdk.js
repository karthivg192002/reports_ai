/**
 * ReportsAI SDK — plug this into any Node.js/browser product.
 * Wraps the AI Reporting Engine REST API.
 *
 * Usage:
 *   const sdk = new ReportsAI({ baseUrl: 'http://localhost:8000' })
 *   await sdk.connect({ db_type: 'mysql', host: '...', ... })
 *   const result = await sdk.query('Show top 10 customers by revenue')
 *   console.log(result.rows, result.sql)
 */

class ReportsAI {
  /**
   * @param {object} opts
   * @param {string} opts.baseUrl   - Base URL of the AI engine (e.g. http://localhost:8000)
   * @param {string} [opts.sessionId] - Session identifier (default: 'default')
   * @param {number} [opts.timeout]   - Request timeout in ms (default: 120000)
   */
  constructor({ baseUrl, sessionId = 'default', timeout = 120_000 }) {
    this.baseUrl = baseUrl.replace(/\/$/, '')
    this.sessionId = sessionId
    this.timeout = timeout
  }

  async _request(method, path, body) {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), this.timeout)

    const opts = {
      method,
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
    }
    if (body) opts.body = JSON.stringify(body)

    try {
      const res = await fetch(`${this.baseUrl}${path}`, opts)
      clearTimeout(timer)
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }))
        throw new Error(err.detail || `HTTP ${res.status}`)
      }
      return res.json()
    } catch (err) {
      clearTimeout(timer)
      throw err
    }
  }

  /**
   * Connect to a database and index its schema.
   * @param {object} config - { db_type, host, port, database, username, password }
   * @returns {Promise<object>} - { tables, table_count, relationship_count }
   */
  async connect(config) {
    return this._request('POST', '/connect-db', {
      ...config,
      session_id: this.sessionId,
    })
  }

  /**
   * Get the full schema for the connected database.
   * @returns {Promise<object>} - { tables, relationships }
   */
  async getSchema() {
    return this._request('GET', `/schema?session_id=${this.sessionId}`)
  }

  /**
   * Run a natural language query.
   * @param {string} nlQuery - Plain English question
   * @param {number} [maxRows=1000]
   * @returns {Promise<object>} - { sql, columns, rows, chart_data, query_id }
   */
  async query(nlQuery, maxRows = 1000) {
    return this._request('POST', '/query', {
      nl_query: nlQuery,
      session_id: this.sessionId,
      max_rows: maxRows,
    })
  }

  /**
   * Get report recommendations based on the schema.
   * @returns {Promise<object[]>} - Array of recommendation objects
   */
  async getRecommendations() {
    const data = await this._request('GET', `/recommendations?session_id=${this.sessionId}`)
    return data.recommendations
  }

  /**
   * Submit feedback on a query result.
   * @param {number} queryId
   * @param {1|-1} feedback - 1 = helpful, -1 = not helpful
   */
  async feedback(queryId, feedback) {
    return this._request('POST', '/feedback', { query_id: queryId, feedback })
  }

  /**
   * Save a named report.
   * @param {object} opts - { name, nl_query, sql_query, chart_type }
   */
  async saveReport(opts) {
    return this._request('POST', '/save-report', {
      ...opts,
      session_id: this.sessionId,
    })
  }

  /**
   * List all saved reports.
   */
  async getSavedReports() {
    const data = await this._request('GET', '/saved-reports')
    return data.reports
  }

  /**
   * Get the export URL for the last query result.
   * @param {'csv'|'excel'} fmt
   * @returns {string} URL to open/download
   */
  exportUrl(fmt = 'csv') {
    return `${this.baseUrl}/export/${fmt}?session_id=${this.sessionId}`
  }

  /**
   * Health check.
   */
  async health() {
    return this._request('GET', '/health')
  }
}

// CommonJS + ESM compatible export
if (typeof module !== 'undefined') module.exports = { ReportsAI }
