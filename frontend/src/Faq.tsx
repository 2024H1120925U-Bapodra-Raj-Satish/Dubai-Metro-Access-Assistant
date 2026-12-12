import { useState } from 'react'
import entries from '../../shared/faq.json'

export function Faq() {
  const [query, setQuery] = useState('')
  const terms = query.toLowerCase().trim().split(/\s+/)
  const matches = entries.filter(({ question, answer, category }) =>
    terms.every(term => `${question} ${answer} ${category}`.toLowerCase().includes(term)),
  )
  return (
    <aside className="card faq" aria-labelledby="faq-title">
      <h2 id="faq-title">Metro FAQ</h2>
      <label htmlFor="faq-search">Search guidance</label>
      <input id="faq-search" type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Try luggage or fares" />
      <div className="faq-list">
        {matches.map(item => (
          <details key={item.question}>
            <summary>{item.question}</summary>
            <p>{item.answer}</p>
            <a href={item.url} target="_blank" rel="noreferrer">Read RTA guidance ↗</a>
          </details>
        ))}
        {!matches.length && <p role="status">No matching questions.</p>}
      </div>
    </aside>
  )
}
