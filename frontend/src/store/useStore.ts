import { create } from 'zustand'
import { generateId } from '@/lib/utils'
import type { Message, Session, MemoryFact } from '@/lib/types'

interface ToolEvent {
  id: string
  tool: string
  args?: Record<string, unknown>
  result?: string
  isResult: boolean
}

interface ChatState {
  // Session management
  sessionId: string
  sessions: Session[]
  messages: Message[]
  toolEvents: ToolEvent[]

  // Streaming state
  isStreaming: boolean
  isThinking: boolean
  streamedText: string
  thoughtText: string

  // Voice
  voiceActive: boolean
  isSpeaking: boolean
  isListening: boolean

  // Model
  selectedModel: string
  availableModels: string[]
  ollamaOk: boolean

  // UI state
  widgetMode: boolean
  setWidgetMode: (v: boolean) => void

  // Memory
  memoryFacts: MemoryFact[]

  // Actions
  newChat: () => void
  setSessionId: (id: string) => void
  setSessions: (s: Session[]) => void
  setMessages: (m: Message[]) => void
  appendMessage: (m: Message) => void
  setStreaming: (v: boolean) => void
  setThinking: (v: boolean) => void
  setStreamedText: (t: string) => void
  setThoughtText: (t: string) => void
  appendStreamedText: (t: string) => void
  addToolEvent: (e: Omit<ToolEvent, 'id'>) => void
  clearToolEvents: () => void
  setVoiceActive: (v: boolean) => void
  setSpeaking: (v: boolean) => void
  setListening: (v: boolean) => void
  setSelectedModel: (m: string) => void
  setAvailableModels: (m: string[], def: string, ok: boolean) => void
  setMemoryFacts: (f: MemoryFact[]) => void
}

export const useStore = create<ChatState>((set) => ({
  sessionId: generateId(),
  sessions: [],
  messages: [],
  toolEvents: [],
  isStreaming: false,
  isThinking: false,
  streamedText: '',
  thoughtText: '',
  voiceActive: false,
  isSpeaking: false,
  isListening: false,
  selectedModel: 'llama3.2:latest',
  availableModels: [],
  ollamaOk: false,
  widgetMode: false,
  memoryFacts: [],

  newChat: () => set({ sessionId: generateId(), messages: [], toolEvents: [], streamedText: '', thoughtText: '' }),
  setSessionId: (id) => set({ sessionId: id }),
  setSessions: (sessions) => set({ sessions }),
  setMessages: (messages) => set({ messages }),
  appendMessage: (m) => set((s) => ({ messages: [...s.messages, m] })),
  setStreaming: (v) => set({ isStreaming: v }),
  setThinking: (v) => set({ isThinking: v }),
  setStreamedText: (t) => set({ streamedText: t }),
  setThoughtText: (t) => set({ thoughtText: t }),
  appendStreamedText: (t) => set((s) => ({ streamedText: s.streamedText + t })),
  addToolEvent: (e) => set((s) => ({ toolEvents: [...s.toolEvents, { ...e, id: generateId() }] })),
  clearToolEvents: () => set({ toolEvents: [] }),
  setVoiceActive: (v) => set({ voiceActive: v }),
  setSpeaking: (v) => set({ isSpeaking: v }),
  setListening: (v) => set({ isListening: v }),
  setSelectedModel: (m) => set({ selectedModel: m }),
  setAvailableModels: (m, def, ok) => set({ availableModels: m, selectedModel: def, ollamaOk: ok }),
  setWidgetMode: (v) => set({ widgetMode: v }),
  setMemoryFacts: (f) => set({ memoryFacts: f }),
}))
