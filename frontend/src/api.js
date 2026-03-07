import { useState } from 'react'

const API_BASE = '/api'

export function useIngest() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [success, setSuccess] = useState(false)

  const ingest = async (file) => {
    setLoading(true)
    setError(null)
    setSuccess(false)
    try {
      const form = new FormData()
      form.append('cv', file)
      const res = await fetch(`${API_BASE}/ingest`, {
        method: 'POST',
        body: form,
      })
      const text = await res.text()
      const data = text ? (() => { try { return JSON.parse(text) } catch { return {} } })() : {}
      const msg = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail
      if (!res.ok) {
        if (res.status === 500 && !msg)
          throw new Error('Backend may have crashed (e.g. out of memory loading the model). Check the backend terminal or try a smaller PDF.')
        throw new Error(msg || (res.status === 500 ? 'Server error. Check the backend terminal.' : 'Upload failed'))
      }
      setSuccess(true)
      return data
    } catch (e) {
      setError(e.message)
      throw e
    } finally {
      setLoading(false)
    }
  }

  return {
    ingest,
    loading,
    error,
    success,
    clearError: () => {
      setError(null)
      setSuccess(false)
    },
  }
}

export function useQuery() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const ask = async (question) => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${API_BASE}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      })
      const data = await res.json().catch(() => ({}))
      const msg = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail
      if (!res.ok) throw new Error(msg || res.statusText || 'Query failed')
      return data.answer
    } catch (e) {
      setError(e.message)
      throw e
    } finally {
      setLoading(false)
    }
  }

  return { ask, loading, error, clearError: () => setError(null) }
}
