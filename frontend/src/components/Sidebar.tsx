import { useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Plus, Trash2, MessageSquare, Brain, ChevronRight } from 'lucide-react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { useStore } from '@/store/useStore'
import { formatTime } from '@/lib/utils'
import VoiceOrb from './VoiceOrb'

import AriaNeuralCore from './AriaNeuralCore'

interface SidebarProps {
  onToggleVoice: () => void
  onStopSpeaking: () => void
}

export default function Sidebar({ onToggleVoice, onStopSpeaking }: SidebarProps) {
  const { sessionId, setSessionId, setMessages, newChat, voiceActive, isSpeaking, isListening, memoryFacts } = useStore()
  const qc = useQueryClient()

  const { data: sessions = [] } = useQuery({
    queryKey: ['sessions'],
    queryFn: api.sessions.list,
    refetchInterval: 5000,
  })

  const { data: memory } = useQuery({
    queryKey: ['memory'],
    queryFn: api.memory.get,
    refetchInterval: 10000,
  })

  useEffect(() => {
    if (memory?.facts) useStore.getState().setMemoryFacts(memory.facts)
  }, [memory])

  const deleteSession = useMutation({
    mutationFn: (id: string) => api.sessions.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['sessions'] }),
  })

  const loadSession = async (id: string) => {
    const msgs = await api.sessions.get(id)
    setSessionId(id)
    setMessages(msgs)
  }

  return (
    <div className="w-[270px] flex-shrink-0 glass border-r border-white/5 flex flex-col h-full z-10">
      {/* Header */}
      <div className="px-5 pt-6 pb-4 flex items-center gap-3">
        <AriaNeuralCore size="sm" />
        <div>
          <h2 className="text-[15px] font-bold text-white leading-none">Aria OS v2.0</h2>
          <div className="flex items-center gap-1.5 mt-1">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            <span className="text-[10px] text-slate-400 font-mono tracking-wider">NEURAL COMPANION ONLINE</span>
          </div>
        </div>
      </div>

      {/* Voice Orb */}
      <div className="px-5 py-4 border-y border-white/5">
        <VoiceOrb
          voiceActive={voiceActive}
          isSpeaking={isSpeaking}
          isListening={isListening}
          onToggle={onToggleVoice}
          onStop={onStopSpeaking}
        />
      </div>

      {/* New Chat */}
      <div className="px-4 pt-4">
        <motion.button
          whileHover={{ y: -1 }}
          whileTap={{ scale: 0.97 }}
          onClick={newChat}
          className="w-full flex items-center gap-2.5 px-4 py-3 rounded-xl border border-white/8 bg-white/[0.02] hover:bg-white/5 text-slate-300 text-sm font-medium transition-colors"
        >
          <Plus className="w-4 h-4" />
          New Chat
        </motion.button>
      </div>

      {/* Sessions */}
      <div className="flex-1 overflow-y-auto px-4 py-3 space-y-1">
        <p className="text-[10px] font-mono text-slate-500 uppercase tracking-widest mb-2 px-1">History</p>
        <AnimatePresence>
          {sessions.map((s: any) => (
            <motion.div
              key={s.id}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -8 }}
              className={`group flex items-center gap-2 px-3 py-2.5 rounded-xl cursor-pointer transition-all ${
                s.id === sessionId
                  ? 'bg-indigo-600/15 border border-indigo-500/25 text-white'
                  : 'hover:bg-white/5 text-slate-400 hover:text-white border border-transparent'
              }`}
              onClick={() => loadSession(s.id)}
            >
              <MessageSquare className="w-3.5 h-3.5 flex-shrink-0 text-slate-500" />
              <div className="flex-1 min-w-0">
                <p className="text-xs font-medium truncate">{s.preview}</p>
                <p className="text-[10px] text-slate-600 font-mono">{s.message_count} msgs</p>
              </div>
              <button
                onClick={(e: React.MouseEvent) => { e.stopPropagation(); deleteSession.mutate(s.id) }}
                className="opacity-0 group-hover:opacity-100 p-1 rounded-lg hover:bg-red-500/20 text-red-400 transition-all"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>

      {/* System Modules */}
      <div className="px-4 pb-4 mt-2">
        <p className="text-[10px] font-mono text-slate-500 uppercase tracking-widest mb-2 px-1">Active Modules</p>
        <div className="grid grid-cols-2 gap-1.5">
          {[
            { label: 'NEURAL', active: true, color: 'bg-indigo-400' },
            { label: 'BROWSER', active: true, color: 'bg-emerald-400' },
            { label: 'MEMORY', active: true, color: 'bg-purple-400' },
            { label: 'OS-HANDS', active: true, color: 'bg-amber-400' },
          ].map(m => (
            <div key={m.label} className="flex items-center gap-1.5 px-2 py-1.5 rounded-lg bg-white/[0.03] border border-white/5">
              <span className={`w-1 h-1 rounded-full ${m.color} ${m.active ? 'animate-pulse' : 'opacity-20'}`} />
              <span className="text-[9px] font-mono font-bold text-slate-400">{m.label}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Memory */}
      <div className="px-4 pb-5 border-t border-white/5 pt-3">
        <div className="flex items-center gap-2 mb-2">
          <Brain className="w-3.5 h-3.5 text-purple-400" />
          <p className="text-[10px] font-mono text-slate-500 uppercase tracking-widest">Memory</p>
          <span className="ml-auto text-[10px] bg-purple-500/15 text-purple-400 px-1.5 py-0.5 rounded font-mono">
            {memoryFacts.length}
          </span>
        </div>
        <div className="space-y-1 max-h-28 overflow-y-auto">
          {memoryFacts.slice(0, 5).map((f, i) => (
            <div key={i} className="flex items-start gap-1.5 text-[11px] text-slate-400">
              <ChevronRight className="w-3 h-3 flex-shrink-0 mt-0.5 text-purple-400/50" />
              <span className="truncate">{f.fact}</span>
            </div>
          ))}
          {memoryFacts.length === 0 && (
            <p className="text-[11px] text-slate-600 italic">No memories yet.</p>
          )}
        </div>
      </div>
    </div>
  )
}
