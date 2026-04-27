import type { Memory, Message, ModelsResponse, Session, WorkspaceStats } from './types'

const BASE = '/api'

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`)
  if (!res.ok) throw new Error(`API ${path} → ${res.status}`)
  return res.json()
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`API ${path} → ${res.status}`)
  return res.json()
}

async function del(path: string) {
  const res = await fetch(`${BASE}${path}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`API ${path} → ${res.status}`)
  return res.json()
}

// ── Sessions ──────────────────────────────────────────────────────────────────
export const api = {
  sessions: {
    list: () => get<{ sessions: Session[] }>('/sessions').then(d => d.sessions),
    get: (id: string) => get<{ messages: Message[] }>(`/sessions/${id}`).then(d => d.messages),
    delete: (id: string) => del(`/sessions/${id}`),
  },

  // ── Memory ─────────────────────────────────────────────────────────────────
  memory: {
    get: () => get<Memory>('/memory'),
    addFact: (fact: string) => post('/memory/fact', { fact }),
    setPreference: (key: string, value: string) => post('/memory/preference', { key, value }),
  },

  // ── Models ─────────────────────────────────────────────────────────────────
  models: {
    list: () => get<ModelsResponse>('/models'),
  },

  // ── Tools ──────────────────────────────────────────────────────────────────
  tools: {
    run: (name: string, args: Record<string, unknown>) => post<{ result: string; error?: string }>('/tool', { name, args }),
  },

  // ── Workspace ──────────────────────────────────────────────────────────────
  workspace: {
    stats: () => get<WorkspaceStats>('/workspace/stats'),
  },

  // ── TTS URL helper ─────────────────────────────────────────────────────────
  tts: {
    url: (text: string) => `/api/tts?text=${encodeURIComponent(text)}&language=en`,
  },

  // ── Chat streaming — returns a ReadableStreamDefaultReader ─────────────────
  chat: {
    stream: async (sessionId: string, message: string, model: string) => {
      const res = await fetch(`${BASE}/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, message, model }),
      })
      if (!res.ok) throw new Error('Chat stream failed')
      return res.body!.getReader()
    },
  },
}
