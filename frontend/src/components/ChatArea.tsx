import { useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Brain } from 'lucide-react'
import { useStore } from '@/store/useStore'
import MessageBubble from './MessageBubble'
import AriaNeuralCore from './AriaNeuralCore'
import ThoughtPill from './ThoughtPill'
import ToolCallCard from './ToolCallCard'

export default function ChatArea() {
  const { messages, isStreaming, isThinking, streamedText, thoughtText, toolEvents } = useStore()
  const bottomRef = useRef<HTMLDivElement>(null)

  // Auto-scroll on new content
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streamedText, toolEvents.length])

  const isEmpty = messages.filter(m => m.role !== 'system').length === 0 && !isStreaming

  return (
    <div className="flex-1 overflow-y-auto px-6 py-6 relative z-10" id="chat-scroll">
      {/* Welcome screen */}
      <AnimatePresence>
        {isEmpty && !isThinking && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="flex flex-col items-center justify-center h-full min-h-[60vh] text-center gap-5"
          >
            <AriaNeuralCore />
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-white mb-2">Aria Voice OS</h1>
              <p className="text-sm text-slate-400 max-w-sm">
                Your local AI with full system access, neural voice, and persistent memory.
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 mt-4 max-w-md w-full">
              {[
                ['📂', 'List project files', 'List files in current folder'],
                ['🌐', 'Search the web', 'Search for latest AI news'],
                ['🐍', 'Run Python', 'Write and run a Python script'],
                ['📊', 'System health', 'Check system stats and health'],
              ].map(([icon, label, cmd]) => (
                <StarterChip key={label} icon={icon} label={label} cmd={cmd} />
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Message history */}
      {messages.filter(m => m.role !== 'system').map((msg, i) => (
        <MessageBubble key={i} message={msg} />
      ))}

      {/* Tool events */}
      <AnimatePresence>
        {toolEvents.map(e => (
          <ToolCallCard key={e.id} tool={e.tool} args={e.args} result={e.result} isResult={e.isResult} />
        ))}
      </AnimatePresence>

      {/* Streaming assistant bubble */}
      <AnimatePresence>
        {isStreaming && (
          <div>
            <ThoughtPill text={thoughtText} isStreaming={true} />
            <MessageBubble
              message={{ role: 'assistant', content: '' }}
              isStreaming={true}
              streamedText={streamedText}
            />
          </div>
        )}
      </AnimatePresence>

      {/* Thinking indicator */}
      <AnimatePresence>
        {isThinking && !isStreaming && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="flex items-center gap-3 mb-6 ml-12"
          >
            <Brain className="w-4 h-4 text-indigo-400 animate-pulse" />
            <span className="text-sm text-slate-400 font-mono">Recursive reasoning active…</span>
            <span className="flex gap-1">
              {[0,1,2].map(i => (
                <span key={i} className="w-1.5 h-1.5 rounded-full bg-indigo-400 animate-bounce"
                  style={{ animationDelay: `${i * 0.15}s` }} />
              ))}
            </span>
          </motion.div>
        )}
      </AnimatePresence>

      <div ref={bottomRef} />
    </div>
  )
}

function StarterChip({ icon, label, cmd }: { icon: string; label: string; cmd: string }) {
  // We'll wire this via event
  const handleClick = () => {
    const event = new CustomEvent('aria:send', { detail: cmd })
    window.dispatchEvent(event)
  }
  return (
    <motion.button
      whileHover={{ y: -2, borderColor: 'rgba(94,106,210,0.5)' }}
      whileTap={{ scale: 0.97 }}
      onClick={handleClick}
      className="glass rounded-xl p-4 text-left transition-colors cursor-pointer border border-white/5 hover:bg-white/5"
    >
      <div className="text-xl mb-1">{icon}</div>
      <div className="text-xs font-medium text-slate-300">{label}</div>
    </motion.button>
  )
}
