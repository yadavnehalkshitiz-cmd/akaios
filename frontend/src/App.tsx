import { useEffect, useRef } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'react-hot-toast'
import ParticleField from '@/components/ParticleField'
import Sidebar from '@/components/Sidebar'
import TopBar from '@/components/TopBar'
import ChatArea from '@/components/ChatArea'
import InputBar from '@/components/InputBar'
import WidgetView from '@/components/WidgetView'
import { useChat } from '@/hooks/useChat'
import { useVoice } from '@/hooks/useVoice'
import { useStore } from '@/store/useStore'
import { getDisplayText } from '@/lib/utils'
import { motion, AnimatePresence } from 'framer-motion'

const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 5000 } } })

function AriaApp() {
  const { sendMessage, stopStream } = useChat()
  const { speak, stopSpeaking, toggleVoice, registerSend } = useVoice()
  const { messages, isStreaming, widgetMode } = useStore()

  // Register sendMessage into voice hook
  useEffect(() => { registerSend(sendMessage) }, [sendMessage, registerSend])

  // Stable ref to speak so the effect never re-runs because of function identity changes
  const speakRef = useRef(speak)
  useEffect(() => { speakRef.current = speak }, [speak])

  // Speak last assistant message when streaming ends
  const lastMsgRef = useRef(messages[messages.length - 1])
  useEffect(() => {
    lastMsgRef.current = messages[messages.length - 1]
  }, [messages])

  useEffect(() => {
    if (!isStreaming) {
      const last = lastMsgRef.current
      if (last?.role === 'assistant' && last.content) {
        const spokenText = getDisplayText(last.content)
        if (spokenText) {
          console.log('[App] Speaking:', spokenText.slice(0, 60))
          speakRef.current(spokenText)
        }
      }
    }
  }, [isStreaming])

  return (
    <div className="h-screen flex overflow-hidden relative bg-[#020208]">
      {/* Background particles */}
      <ParticleField />

      {/* Left sidebar - hidden in widget mode */}
      {!widgetMode && (
        <Sidebar onToggleVoice={toggleVoice} onStopSpeaking={stopSpeaking} />
      )}

      {/* Main area */}
      <div className="flex-1 flex flex-col overflow-hidden z-10">
        <TopBar />
        
        <AnimatePresence mode="wait">
          {widgetMode ? (
            <motion.div
              key="widget"
              initial={{ opacity: 0, scale: 0.98 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 1.02 }}
              className="flex-1 flex flex-col"
            >
              <WidgetView />
            </motion.div>
          ) : (
            <motion.div
              key="full"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex-1 flex flex-col overflow-hidden"
            >
              <ChatArea />
              <InputBar onSend={sendMessage} onStop={stopStream} />
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <Toaster
        position="bottom-right"
        toastOptions={{
          style: { background: 'rgba(15,15,37,0.95)', color: '#f0f0ff', border: '1px solid rgba(255,255,255,0.08)' },
        }}
      />
    </div>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={qc}>
      <AriaApp />
    </QueryClientProvider>
  )
}
