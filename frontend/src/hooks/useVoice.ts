import { useCallback, useRef, useEffect } from 'react'
import toast from 'react-hot-toast'
import { useStore } from '@/store/useStore'
import { api } from '@/lib/api'
import { stripTags } from '@/lib/utils'

// Singleton AudioContext and Analyser - survives across renders
let _audioCtx: AudioContext | null = null
let _analyser: AnalyserNode | null = null

function getAudioCtx(): { ctx: AudioContext; analyser: AnalyserNode } {
  if (!_audioCtx || _audioCtx.state === 'closed') {
    _audioCtx = new AudioContext({ sampleRate: 16000 })
    _analyser = _audioCtx.createAnalyser()
    _analyser.fftSize = 256
    _analyser.connect(_audioCtx.destination)
  }
  return { ctx: _audioCtx, analyser: _analyser! }
}

export function useVoice() {
  const { voiceActive, isSpeaking, isListening, isStreaming, isThinking,
    setVoiceActive, setSpeaking, setListening } = useStore()

  const recognitionRef = useRef<any>(null)
  const queueRef = useRef<string[]>([])
  const playingRef = useRef(false)
  const sendMessageRef = useRef<((t: string) => void) | null>(null)
  const stopRef = useRef(false)
  const stopSpeakingRef = useRef<() => void>(() => {})

  // Initialize speech recognition
  useEffect(() => {
    const Win = window as any
    const SR = Win.webkitSpeechRecognition || Win.SpeechRecognition
    if (!SR) return

    const rec = new SR()
    rec.continuous = false
    rec.interimResults = false
    rec.lang = 'hi-IN' // Support Hindi and English input
    rec.onresult = (e: any) => {
      const text = e.results[e.results.length - 1][0].transcript.trim()
      console.log('[Voice] STT:', text)
      
      // BARGE-IN: If Aria is talking, stop her immediately
      if (playingRef.current) {
        console.log('[Voice] Barge-in detected, stopping audio.')
        stopSpeakingRef.current()
      }

      if (text && sendMessageRef.current) {
        sendMessageRef.current(text)
      }
    }
    rec.onend = () => setListening(false)
    recognitionRef.current = rec
  }, [setListening])



  // Auto-listen when voice is active and Aria isn't talking
  useEffect(() => {
    const rec = recognitionRef.current
    if (!rec) return
    const shouldListen = voiceActive && !isStreaming && !isThinking
    if (shouldListen) {
      try { rec.start(); setListening(true) } catch { /* already listening */ }
    } else {
      try { rec.abort(); setListening(false) } catch { /* not listening */ }
    }
  }, [voiceActive, isSpeaking, isStreaming, isThinking, setListening])

  /**
   * Core audio player — uses AudioContext instead of new Audio()
   * This bypasses ALL browser autoplay restrictions because the AudioContext
   * is already unlocked when the user clicks the Voice toggle button.
   */
  const playAudioFromUrl = useCallback(async (url: string): Promise<void> => {
    return new Promise(async (resolve) => {
      try {
        const { ctx, analyser } = getAudioCtx()

        // Resume context if suspended (e.g., after tab inactivity)
        if (ctx.state === 'suspended') await ctx.resume()

        const response = await fetch(url)
        if (!response.ok) {
          console.error('[Voice] TTS fetch failed:', response.status)
          toast.error("Aria's voice engine is unavailable. Check the backend.")
          return resolve()
        }

        const arrayBuffer = await response.arrayBuffer()
        if (!arrayBuffer || arrayBuffer.byteLength < 44) {
          console.warn('[Voice] Empty or too-small audio buffer:', arrayBuffer?.byteLength)
          toast.error("Audio generation failed or timed out. Switching to text mode.")
          return resolve()
        }

        console.log(`[Voice] Decoding ${arrayBuffer.byteLength} bytes of audio`)
        const audioBuffer = await ctx.decodeAudioData(arrayBuffer)

        if (stopRef.current) return resolve()

        const source = ctx.createBufferSource()
        source.buffer = audioBuffer
        source.connect(analyser) // Connect to analyser instead of direct destination
        source.onended = () => {
          // Suspend the context to free up resources when not playing
          if (ctx.state === 'running') ctx.suspend().catch(console.error)
          resolve()
        }
        source.start(0)
      } catch (err) {
        console.error('[Voice] AudioContext decode/play failed:', err)
        // Suspend context on error as well
        const { ctx } = getAudioCtx()
        if (ctx.state === 'running') ctx.suspend().catch(console.error)
        resolve()
      }
    })
  }, [])

  const processQueue = useCallback(async () => {
    if (playingRef.current || queueRef.current.length === 0) return
    playingRef.current = true
    stopRef.current = false
    setSpeaking(true)

    while (queueRef.current.length > 0) {
      if (stopRef.current) break
      const text = queueRef.current.shift()!
      const clean = stripTags(text).trim()
      if (!clean || clean.length < 2) continue

      console.log('[Voice] TTS:', clean.slice(0, 60))
      await playAudioFromUrl(api.tts.url(clean))
    }

    playingRef.current = false
    setSpeaking(false)
  }, [setSpeaking, playAudioFromUrl])

  const speak = useCallback((text: string) => {
    if (!voiceActive) return
    const clean = stripTags(text).trim()
    if (!clean || clean.length < 2) return
    console.log('[Voice] Queued:', clean.slice(0, 60))
    queueRef.current.push(clean)
    processQueue()
  }, [voiceActive, processQueue])

  const stopSpeaking = useCallback(() => {
    console.log('[Voice] STOP')
    stopRef.current = true
    queueRef.current = []
    playingRef.current = false
    setSpeaking(false)
    // Close and reset the audio context to stop any playing audio immediately
    if (_audioCtx) {
      _audioCtx.close().catch(console.error)
      _audioCtx = null
      _analyser = null
    }
  }, [setSpeaking])

  // Sync stopSpeakingRef
  useEffect(() => {
    stopSpeakingRef.current = stopSpeaking
  }, [stopSpeaking])

  const toggleVoice = useCallback(() => {
    const newState = !voiceActive
    console.log('[Voice] Toggle:', newState)
    setVoiceActive(newState)

    if (newState) {
      // CRITICAL: Unlock the AudioContext on user gesture
      const { ctx } = getAudioCtx()
      ctx.resume().then(() => {
        console.log('[Voice] AudioContext unlocked, state:', ctx.state)
      })
    } else {
      stopSpeaking()
    }
  }, [voiceActive, setVoiceActive, stopSpeaking])

  const registerSend = useCallback((fn: (t: string) => void) => {
    sendMessageRef.current = fn
  }, [])

  return { 
    speak, 
    stopSpeaking, 
    toggleVoice, 
    registerSend, 
    voiceActive, 
    isSpeaking, 
    isListening,
    analyser: _analyser 
  }
}
