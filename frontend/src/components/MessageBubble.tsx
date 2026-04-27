import { useEffect, useRef } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { motion } from 'framer-motion'
import gsap from 'gsap'
import { cn, getDisplayText } from '@/lib/utils'
import type { Message } from '@/lib/types'

interface MessageBubbleProps {
  message: Message
  isStreaming?: boolean
  streamedText?: string
}

export default function MessageBubble({ message, isStreaming, streamedText }: MessageBubbleProps) {
  const bubbleRef = useRef<HTMLDivElement>(null)
  const isUser = message.role === 'user'
  
  const rawContent = isStreaming ? (streamedText ?? '') : message.content
  const content = isUser ? rawContent : getDisplayText(rawContent)

  // GSAP entrance
  useEffect(() => {
    if (!bubbleRef.current) return
    gsap.fromTo(bubbleRef.current,
      { opacity: 0, y: 14, scale: 0.97 },
      { opacity: 1, y: 0, scale: 1, duration: 0.45, ease: 'power3.out' }
    )
  }, [])

  return (
    <div ref={bubbleRef} className={cn('flex gap-3 mb-6', isUser && 'flex-row-reverse')}>
      {/* Avatar */}
      <motion.div
        initial={{ scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ type: 'spring', stiffness: 300, damping: 20 }}
        className={cn(
          'flex-shrink-0 w-9 h-9 rounded-xl flex items-center justify-center text-sm font-bold shadow-lg',
          isUser
            ? 'bg-gradient-to-br from-pink-500 to-purple-700 text-white'
            : 'bg-gradient-to-br from-indigo-600 to-violet-700 text-white'
        )}
      >
        {isUser ? 'U' : '⚡'}
      </motion.div>

      {/* Bubble */}
      <div className={cn('max-w-[78%] min-w-[48px]', isUser && 'items-end flex flex-col')}>
        <div className={cn(
          'px-4 py-3 rounded-2xl text-[15px] leading-relaxed',
          isUser
            ? 'bg-gradient-to-br from-slate-800 to-slate-900 text-white rounded-tr-md border border-white/5 shadow-xl'
            : 'text-slate-200 rounded-tl-md',
        )}>
          {isUser ? (
            <p className="whitespace-pre-wrap">{content}</p>
          ) : (
            <div className="prose-aria">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {content || (isStreaming ? '' : '…')}
              </ReactMarkdown>
              {isStreaming && content && <span className="cursor-blink" />}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
