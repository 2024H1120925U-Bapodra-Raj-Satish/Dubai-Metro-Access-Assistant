import sample from '../../shared/sample-chat.json'

export type Provider = 'foundry' | 'gemini'
export type Citation = { title: string; url: string }
export type ChatResponse = { answer: string; citations: Citation[]; checklist: string[] }

export const scenario = 'I’m taking the Dubai Metro for the first time with a suitcase, and my friend uses a wheelchair. What should we check before leaving?'
export const preview: ChatResponse = sample

export async function ask(question: string, provider: Provider): Promise<ChatResponse> {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, provider }),
    signal: AbortSignal.timeout(120_000),
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    throw new Error(typeof payload?.detail === 'string' ? payload.detail : 'The assistant is unavailable. Try again or browse the FAQ.')
  }
  return response.json()
}
