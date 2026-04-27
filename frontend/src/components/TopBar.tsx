import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Cpu, Layout } from 'lucide-react'
import { api } from '@/lib/api'
import { useStore } from '@/store/useStore'
import { cn } from '@/lib/utils'

export default function TopBar() {
  const { selectedModel, setSelectedModel, ollamaOk, availableModels, setAvailableModels, widgetMode, setWidgetMode } = useStore()

  useQuery({
    queryKey: ['models'],
    queryFn: async () => {
      const d = await api.models.list()
      setAvailableModels(d.models, d.default, d.ollama_ok)
      return d
    },
    refetchInterval: 30000,
  })

  return (
    <div className="flex items-center justify-between px-6 py-3 border-b border-white/5 glass z-10">
      <div className="flex items-center gap-3">
        <h1 className="text-sm font-bold text-white tracking-tight">Aria Voice OS</h1>
        <span className="text-[10px] font-mono text-slate-500 bg-white/5 px-2 py-0.5 rounded">v3.0</span>
      </div>

      <div className="flex items-center gap-2">
        <Cpu className="w-3.5 h-3.5 text-indigo-400" />
        <select
          value={selectedModel}
          onChange={e => setSelectedModel(e.target.value)}
          className="bg-transparent border-none outline-none text-xs text-slate-300 font-mono cursor-pointer"
        >
          {availableModels.length === 0 ? (
            <option value={selectedModel} className="bg-slate-900">{selectedModel}</option>
          ) : (
            availableModels.map(m => <option key={m} value={m} className="bg-slate-900">{m}</option>)
          )}
        </select>
      </div>

      <div className="flex items-center gap-2">
        <motion.div
          animate={{ scale: [1, 1.3, 1] }}
          transition={{ duration: 2, repeat: Infinity }}
          className={cn('w-2 h-2 rounded-full', ollamaOk ? 'bg-emerald-400' : 'bg-red-400')}
        />
        <span className="text-[10px] font-mono text-slate-500 mr-2">
          {ollamaOk ? 'Ollama Online' : 'Ollama Offline'}
        </span>

        <button
          onClick={() => setWidgetMode(!widgetMode)}
          className={cn(
            "p-1.5 rounded-lg transition-colors",
            widgetMode ? "bg-indigo-500/20 text-indigo-400" : "hover:bg-white/5 text-slate-500"
          )}
          title={widgetMode ? "Exit Widget Mode" : "Enter Widget Mode"}
        >
          <Layout className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}
