import { motion, AnimatePresence } from 'framer-motion'
import { Zap } from 'lucide-react'

interface ThoughtPillProps {
  text: string
  isStreaming?: boolean
}

export default function ThoughtPill({ text, isStreaming }: ThoughtPillProps) {
  return (
    <AnimatePresence>
      {text && (
        <motion.div
          initial={{ opacity: 0, y: -6, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, scale: 0.95 }}
          transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
          className="thought-shimmer rounded-2xl border border-purple-500/20 px-4 py-3 mb-3"
        >
          <div className="flex items-center gap-2 mb-1.5">
            <Zap className="w-3 h-3 text-purple-400" />
            <span className="text-[10px] font-mono font-bold tracking-widest text-purple-400 uppercase">
              Neural Reasoning
            </span>
            {isStreaming && (
              <span className="ml-auto flex gap-1">
                {[0,1,2].map(i => (
                  <span
                    key={i}
                    className="inline-block w-1 h-1 rounded-full bg-purple-400 animate-bounce"
                    style={{ animationDelay: `${i * 0.15}s` }}
                  />
                ))}
              </span>
            )}
          </div>
          <p className="text-xs font-mono text-purple-200/70 leading-relaxed">{text}</p>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
