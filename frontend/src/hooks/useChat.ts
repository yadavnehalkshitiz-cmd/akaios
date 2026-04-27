import { useCallback, useRef } from 'react'
import { api } from '@/lib/api'
import { extractThought, getDisplayText } from '@/lib/utils'
import { useStore } from '@/store/useStore'
import type { StreamEvent } from '@/lib/types'
// import { useVoice } from './useVoice' // Removed to keep speak logic in App.tsx

export function useChat() {
  const store = useStore()
  // const { speak } = useVoice()
  const readerRef = useRef<ReadableStreamDefaultReader<Uint8Array> | null>(null)

  const sendMessage = useCallback(async (text: string) => {
    if (!text.trim() || store.isStreaming) return

    // Optimistically add user message
    store.appendMessage({ role: 'user', content: text })
    store.setStreaming(true)
    store.setThinking(true)
    store.setStreamedText('')
    store.setThoughtText('')
    store.clearToolEvents()

    const decoder = new TextDecoder()
    let buffer = ''
    let fullText = ''

    try {
      const reader = await api.chat.stream(store.sessionId, text, store.selectedModel)
      readerRef.current = reader

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() ?? ''

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          try {
            const event = JSON.parse(line.slice(6)) as StreamEvent
            switch (event.type) {
              case 'token': {
                store.setThinking(false)
                fullText += event.content
                // Update thought pill
                const thought = extractThought(fullText)
                if (thought) store.setThoughtText(thought)
                // Update visible text
                store.setStreamedText(getDisplayText(fullText))
                break
              }
              case 'tool_start':
                store.addToolEvent({ tool: 'system', args: {}, isResult: false, result: `Turn ${event.turn ?? '?'}: Running ${event.count} tool(s)…` })
                break
              case 'tool_call':
                store.addToolEvent({ tool: event.tool, args: event.args, isResult: false })
                break
              case 'tool_result':
                store.addToolEvent({ tool: event.tool, result: event.result, isResult: true })
                break
              case 'agent_thought':
                store.addToolEvent({ tool: 'system', isResult: false, result: `Observing results, planning turn ${event.turn ?? '?' }…` })
                break
            }
          } catch { /* skip malformed lines */ }
        }
      }

      // Finalize: push assistant message into history
      store.appendMessage({ role: 'assistant', content: fullText })
      store.setStreamedText('')
      store.setThoughtText('')
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Unknown error'
      store.appendMessage({ role: 'assistant', content: `Error: ${msg}` })
    } finally {
      store.setStreaming(false)
      store.setThinking(false)
      readerRef.current = null
    }
  }, [store])

  const stopStream = useCallback(() => {
    readerRef.current?.cancel()
    store.setStreaming(false)
    store.setThinking(false)
  }, [store])

  return { sendMessage, stopStream }
}
