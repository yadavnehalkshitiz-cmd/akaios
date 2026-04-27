import { useEffect, useRef, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Send, Square, Mic } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useStore } from '@/store/useStore'

interface InputBarProps {
  onSend: (text: string) => void
  onStop: () => void
}

export default function InputBar({ onSend, onStop }: InputBarProps) {
  const { isStreaming, isListening, voiceActive } = useStore()
  const [value, setValue] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const handleSubmit = useCallback(() => {
    const trimmed = value.trim()
    if (!trimmed || isStreaming) return
    onSend(trimmed)
    setValue('')
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
  }, [value, isStreaming, onSend])

  const handleKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit()
    }
  }

  const autoResize = () => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 200) + 'px'
  }

  // Listen to starter chip custom events → auto-send
  useEffect(() => {
    const handler = (e: Event) => {
      const text = (e as CustomEvent<string>).detail
      if (text) {
        onSend(text)
      }
    }
    window.addEventListener('aria:send', handler)
    return () => window.removeEventListener('aria:send', handler)
  }, [onSend])

  // Auto-focus on mount
  useEffect(() => { textareaRef.current?.focus() }, [])

  return (
    <div className="px-4 pb-6 pt-2 z-10 relative">
      <motion.div
        animate={{
          boxShadow: isStreaming
            ? '0 0 0 2px rgba(94,106,210,0.4), 0 20px 40px rgba(0,0,0,0.4)'
            : isListening
            ? '0 0 0 2px rgba(255,66,100,0.4), 0 20px 40px rgba(0,0,0,0.4)'
            : '0 0 0 1px rgba(255,255,255,0.06), 0 20px 40px rgba(0,0,0,0.3)',
        }}
        transition={{ duration: 0.3 }}
        className="glass rounded-2xl px-4 py-3 flex items-end gap-3"
      >
        {/* Mic indicator */}
        <AnimatePresence>
          {voiceActive && (
            <motion.div
              initial={{ opacity: 0, scale: 0 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0 }}
              className={cn(
                'flex-shrink-0 w-8 h-8 rounded-xl flex items-center justify-center mb-0.5',
                isListening ? 'bg-red-500/20 text-red-400' : 'bg-white/5 text-slate-500',
              )}
            >
              <Mic className={cn('w-4 h-4', isListening && 'animate-pulse')} />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Textarea */}
        <textarea
          ref={textareaRef}
          value={value}
          onChange={e => { setValue(e.target.value); autoResize() }}
          onKeyDown={handleKey}
          placeholder={isListening ? 'Listening…' : 'Message Aria…'}
          rows={1}
          disabled={isStreaming && !value}
          className={cn(
            'flex-1 bg-transparent border-none outline-none resize-none',
            'text-white placeholder:text-slate-500 font-sans text-[15px] leading-relaxed',
            'max-h-[200px] overflow-y-auto py-0.5',
          )}
        />

        {/* Send / Stop button */}
        <motion.button
          whileTap={{ scale: 0.9 }}
          onClick={isStreaming ? onStop : handleSubmit}
          disabled={!isStreaming && !value.trim()}
          className={cn(
            'flex-shrink-0 w-9 h-9 rounded-xl flex items-center justify-center transition-all',
            'disabled:opacity-30 disabled:cursor-not-allowed',
            isStreaming
              ? 'bg-red-500/20 text-red-400 hover:bg-red-500/30'
              : 'bg-indigo-600 text-white hover:bg-indigo-500 shadow-lg shadow-indigo-500/30',
          )}
        >
          {isStreaming ? <Square className="w-3.5 h-3.5 fill-current" /> : <Send className="w-4 h-4" />}
        </motion.button>
      </motion.div>

      <p className="text-center text-[10px] text-slate-600 mt-2 font-mono">
        Enter to send · Shift+Enter newline · Voice OS {voiceActive ? 'ON' : 'OFF'}
      </p>
    </div>
  )
}
