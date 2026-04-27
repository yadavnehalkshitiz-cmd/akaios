import { motion } from 'framer-motion'
import { Terminal, CheckCircle, XCircle, Loader } from 'lucide-react'
import { cn } from '@/lib/utils'

interface ToolCallCardProps {
  tool: string
  args?: Record<string, unknown>
  result?: string
  isResult: boolean
}

export default function ToolCallCard({ tool, args, result, isResult }: ToolCallCardProps) {
  const isSystem = tool === 'system'
  const isError = result?.toLowerCase().includes('error') || result?.toLowerCase().includes('failed')

  return (
    <motion.div
      initial={{ opacity: 0, x: -8 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.25 }}
      className={cn(
        'tool-pill',
        isResult && !isError && 'result',
        isResult && isError && 'error',
      )}
    >
      <div className="flex items-center gap-2 mb-1">
        {isSystem ? (
          <Loader className="w-3 h-3 text-slate-400 animate-spin" />
        ) : isResult ? (
          isError
            ? <XCircle className="w-3 h-3 text-red-400" />
            : <CheckCircle className="w-3 h-3 text-emerald-400" />
        ) : (
          <Terminal className="w-3 h-3 text-indigo-400" />
        )}
        <span className={cn(
          'font-bold text-[11px] uppercase tracking-wider',
          isResult ? (isError ? 'text-red-400' : 'text-emerald-400') : 'text-indigo-300',
        )}>
          {isResult ? `✓ ${tool}` : `⚙ ${tool}`}
        </span>
      </div>

      {!isResult && args && Object.keys(args).length > 0 && (
        <div className="text-slate-400 text-[11px] truncate">
          {JSON.stringify(args).slice(0, 120)}
          {JSON.stringify(args).length > 120 ? '…' : ''}
        </div>
      )}

      {result && (
        <div className={cn(
          'text-[11px] mt-1 leading-relaxed',
          isError ? 'text-red-300/80' : 'text-slate-300/80',
        )}>
          {result.slice(0, 200)}{result.length > 200 ? '…' : ''}
        </div>
      )}
    </motion.div>
  )
}
