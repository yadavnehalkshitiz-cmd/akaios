// ── Types ──────────────────────────────────────────────────────────────────────
export type Role = 'user' | 'assistant' | 'system'

export interface Message {
  role: Role
  content: string
  id?: string
  timestamp?: string
}

export interface Session {
  id: string
  preview: string
  message_count: number
  modified: string
}

export interface MemoryFact {
  fact: string
  timestamp: string
}

export interface Memory {
  facts: MemoryFact[]
  preferences: Record<string, string>
}

export type StreamEvent =
  | { type: 'token'; content: string }
  | { type: 'tool_start'; turn: number; count: number }
  | { type: 'tool_call'; tool: string; args: Record<string, unknown> }
  | { type: 'tool_result'; tool: string; result: string }
  | { type: 'agent_thought'; turn: number }
  | { type: 'done' }
  | { type: 'error'; message: string }

export interface Model {
  name: string
}

export interface ModelsResponse {
  models: string[]
  default: string
  ollama_ok: boolean
}

export interface WorkspaceStats {
  python_files: number
  commands: number
  tools: number
  modules: number
}
