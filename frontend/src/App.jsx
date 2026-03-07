import { useState } from 'react'
import { useIngest, useQuery } from './api'
import './App.css'

function App() {
  const [pdfFile, setPdfFile] = useState(null)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState(null)
  const [cvReady, setCvReady] = useState(false)

  const {
    ingest,
    loading: ingestLoading,
    error: ingestError,
    success: ingestSuccess,
    clearError: clearIngestError,
  } = useIngest()
  const { ask, loading: queryLoading, error: queryError, clearError: clearQueryError } = useQuery()

  const handleUpload = async (e) => {
    clearIngestError()
    const file = e.target.files?.[0]
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.pdf')) return
    setPdfFile(file)
    try {
      await ingest(file)
      setCvReady(true)
    } catch (_) {}
  }

  const handleAsk = async (e) => {
    e.preventDefault()
    if (!question.trim()) return
    clearQueryError()
    setAnswer(null)
    try {
      const result = await ask(question.trim())
      setAnswer(result)
    } catch (_) {}
  }

  return (
    <div className="app">
      <header className="header">
        <h1>CV Analysis RAG</h1>
        <p className="tagline">Upload a CV (PDF) and ask questions about it.</p>
      </header>

      <main className="main">
        <section className="card upload-section">
          <h2>1. Upload CV (PDF)</h2>
          <form className="upload-form" onSubmit={(e) => e.preventDefault()}>
            <label className="file-label">
              <input
                type="file"
                accept=".pdf"
                onChange={handleUpload}
                disabled={ingestLoading}
              />
              <span className="file-button">
                {ingestLoading ? 'Processing…' : pdfFile ? pdfFile.name : 'Choose PDF'}
              </span>
            </label>
          </form>
          {ingestError && <p className="message error">{ingestError}</p>}
          {ingestSuccess && (
            <p className="message success">CV indexed. You can ask questions below.</p>
          )}
        </section>

        <section className="card query-section">
          <h2>2. Ask a question</h2>
          <form className="query-form" onSubmit={handleAsk}>
            <input
              type="text"
              placeholder="e.g. What are my skills?"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              disabled={!cvReady || queryLoading}
              className="query-input"
            />
            <button
              type="submit"
              disabled={!cvReady || queryLoading || !question.trim()}
              className="btn primary"
            >
              {queryLoading ? 'Thinking…' : 'Ask'}
            </button>
          </form>
          {queryError && <p className="message error">{queryError}</p>}
          {answer != null && (
            <div className="answer-box">
              <strong>Answer:</strong>
              <p>{answer}</p>
            </div>
          )}
        </section>
      </main>

      <footer className="footer">
        <p>API: <code>uvicorn app:app --reload</code> (8000). Frontend: 3000.</p>
      </footer>
    </div>
  )
}

export default App
