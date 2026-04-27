import { motion, AnimatePresence } from 'framer-motion'
import { Brain, Search, Info } from 'lucide-react'
import VoiceOrb from './VoiceOrb'
import InputBar from './InputBar'
import { useStore } from '@/store/useStore'
import { useVoice } from '@/hooks/useVoice'
import { useChat } from '@/hooks/useChat'
import { getDisplayText } from '@/lib/utils'

export default function WidgetView() {
  const { messages, isStreaming, isThinking, streamedText, thoughtText, voiceActive, isSpeaking, isListening } = useStore()
  const { sendMessage, stopStream } = useChat()
  const { toggleVoice, stopSpeaking } = useVoice()

  // Get last text for display in widget
  const lastAssistantMsg = messages.filter(m => m.role === 'assistant').pop()
  const displayContent = isStreaming ? streamedText : getDisplayText(lastAssistantMsg?.content || '')

  return (
    <div className="flex-1 flex flex-col items-center justify-center relative p-6">
      <div className="w-full max-w-lg flex flex-col items-center gap-8">
        
        {/* Core Neural Visualizer */}
        <div className="relative mb-4">
          <VoiceOrb 
            voiceActive={voiceActive}
            isSpeaking={isSpeaking}
            isListening={isListening}
            onToggle={toggleVoice}
            onStop={stopSpeaking}
          />
        </div>

        {/* Status / Output Display */}
        <div className="w-full min-h-[120px] glass rounded-2xl p-6 flex flex-col items-center justify-center text-center relative overflow-hidden border border-white/10">
          <AnimatePresence mode="wait">
            {isThinking && !isStreaming ? (
              <motion.div
                key="thinking"
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 1.05 }}
                className="flex flex-col items-center gap-2"
              >
                <Brain className="w-6 h-6 text-indigo-400 animate-pulse mb-1" />
                <p className="text-sm font-mono text-indigo-300">Aria is thinking...</p>
                <p className="text-[10px] text-slate-500 uppercase tracking-widest animate-pulse">Recursive analysis active</p>
              </motion.div>
            ) : displayContent ? (
              <motion.div
                key="content"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="w-full"
              >
                <p className="text-base text-white leading-relaxed line-clamp-4">
                  {displayContent}
                </p>
                {thoughtText && isStreaming && (
                  <p className="text-[10px] text-indigo-400/60 font-mono mt-3 italic">
                    thought: {thoughtText}
                  </p>
                )}
              </motion.div>
            ) : (
              <motion.div
                key="idle"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex flex-col items-center gap-1"
              >
                <p className="text-sm text-slate-400">Ready for commands</p>
                <p className="text-[10px] text-slate-600 font-mono">Listening for wake word...</p>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Ambient Glow */}
          <div className={`absolute -bottom-20 left-1/2 -translate-x-1/2 w-40 h-40 rounded-full blur-[80px] transition-colors duration-1000 ${
            isSpeaking ? 'bg-emerald-500/20' : isListening ? 'bg-red-500/20' : 'bg-indigo-500/10'
          }`} />
        </div>

        {/* Input Bar */}
        <div className="w-full">
          <InputBar onSend={sendMessage} onStop={stopStream} />
        </div>

        {/* Quick Actions */}
        <div className="flex gap-4">
          <button className="flex items-center gap-2 text-[10px] text-slate-500 hover:text-white transition-colors">
            <Search className="w-3 h-3" />
            WEB RESEARCH
          </button>
          <button className="flex items-center gap-2 text-[10px] text-slate-500 hover:text-white transition-colors">
            <Info className="w-3 h-3" />
            SYSTEM LOGS
          </button>
        </div>
      </div>
    </div>
  )
}
