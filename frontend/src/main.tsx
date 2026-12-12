import { useEffect, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { ask, preview, scenario, type ChatResponse, type Provider } from './chat'
import { Faq } from './Faq'
import './style.css'

function App() {
  const [question, setQuestion] = useState('')
  const [response, setResponse] = useState<ChatResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [mode, setMode] = useState('')
  const [provider, setProvider] = useState<Provider>('foundry')

  useEffect(() => {
    fetch('/healthz').then(result => result.ok ? result.json() : null)
      .then(health => setMode(health?.mode ?? '')).catch(() => {})
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!question.trim() || loading) return
    setLoading(true)
    setError('')
    setResponse(null)
    try {
      setResponse(await ask(question.trim(), provider))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'The assistant is unavailable.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <header>
        <div className="wrap mast">
          <div className="identity">
            <span className="mark" aria-hidden="true">M</span>
            <div><strong>Dubai Metro Access Assistant</strong><small>Independent AI-103 capstone</small></div>
          </div>
          <div className="mast-links">
            {mode === 'mock' && <span className="mode">Mock mode</span>}
            <a className="rta" href="https://www.rta.ae/wps/portal/rta/ae/public-transport/metro/about-metro?lang=en" target="_blank" rel="noreferrer">
              <img src="/metro/rta-logo.png" alt="Dubai Roads and Transport Authority" />
              <span>RTA guidance ↗</span>
            </a>
          </div>
        </div>
      </header>
      <main className="wrap">
        <section className="intro" aria-labelledby="page-title">
          <img className="hero-image" src="/metro/dubai-metro.webp" alt="Dubai Metro train on an elevated track beside the Dubai skyline" fetchPriority="high" />
          <div className="hero-copy">
            <h1 id="page-title">Plan your first<br /><span>Dubai Metro ride.</span></h1>
            <p>Check nol fares, luggage rules and step-free access before you leave.</p>
          </div>
        </section>
        <div className="layout">
          <section className="card" aria-labelledby="chat-title">
            <h2 id="chat-title">Ask about your trip</h2>
            <form onSubmit={submit}>
              <div className="provider-control">
                <label htmlFor="provider">AI provider</label>
                <select id="provider" value={provider} disabled={loading} onChange={event => {
                  setProvider(event.target.value === 'gemini' ? 'gemini' : 'foundry')
                  setResponse(null)
                  setError('')
                }}>
                  <option value="foundry">Microsoft Foundry</option>
                  <option value="gemini">Google Gemini</option>
                </select>
              </div>
              {mode === 'mock' && <p className="provider-note">Both selections use local sample guidance in mock mode.</p>}
              <label htmlFor="question">Your question</label>
              <textarea id="question" rows={4} maxLength={2000} value={question} onChange={event => setQuestion(event.target.value)} placeholder="What would you like to check before leaving?" />
              <div className="actions">
                <button type="submit" disabled={loading || !question.trim()}>Ask assistant <span aria-hidden="true">→</span></button>
                <button type="button" className="secondary" disabled={loading} onClick={() => setQuestion(scenario)}>Use example question</button>
                <button type="button" className="secondary" disabled={loading} onClick={() => { setError(''); setResponse(preview) }}>View sample response</button>
              </div>
            </form>
            {loading && <p role="status">Checking guidance…</p>}
            {error && <p className="error" role="alert">{error}</p>}
            {response && (
              <div className="response" aria-live="polite">
                <h3>Trip guidance</h3><p className="answer">{response.answer}</p>
                {!!response.citations.length && <><h3>RTA sources</h3><ul className="sources">{response.citations.map(citation =>
                  <li key={citation.url}><a href={citation.url} target="_blank" rel="noreferrer">{citation.title} ↗</a></li>,
                )}</ul></>}
                {!!response.checklist.length && <><h3>Before you leave</h3><ul className="checklist">{response.checklist.map(item =>
                  <li key={item}><label><input type="checkbox" /><span>{item}</span></label></li>,
                )}</ul></>}
              </div>
            )}
          </section>
          <Faq />
        </div>
        <footer className="photo-credit">
          Photo by <a href="https://commons.wikimedia.org/wiki/File:5018_Dubai_Metro_in_Dubai_UAE.png">Tim Adams</a>,
          {' '}<a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a>, cropped for display.
        </footer>
      </main>
    </>
  )
}

createRoot(document.getElementById('root')!).render(<App />)
