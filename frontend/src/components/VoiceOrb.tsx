import { useEffect, useRef } from 'react'
import gsap from 'gsap'
import { motion } from 'framer-motion'
import { Mic, MicOff, Volume2, VolumeX } from 'lucide-react'
import { useVoice } from '@/hooks/useVoice'
import { cn } from '@/lib/utils'

interface VoiceOrbProps {
  voiceActive: boolean
  isSpeaking: boolean
  isListening: boolean
  onToggle: () => void
  onStop: () => void
}

export default function VoiceOrb({ voiceActive, isSpeaking, isListening, onToggle, onStop }: VoiceOrbProps) {
  const { analyser } = useVoice()
  const orbRef = useRef<HTMLDivElement>(null)
  const ringsRef = useRef<HTMLDivElement[]>([])

  useEffect(() => {
    if (!orbRef.current) return
    const orb = orbRef.current

    if (isSpeaking && analyser) {
      let raf: number
      const dataArray = new Uint8Array(analyser.frequencyBinCount)

      const update = () => {
        analyser.getByteFrequencyData(dataArray)
        const average = dataArray.reduce((a, b) => a + b, 0) / dataArray.length
        const intensity = average / 128

        gsap.to(orb, { scale: 1 + intensity * 0.2, duration: 0.1 })
        
        ringsRef.current.forEach((r, i) => {
          const ringIntensity = dataArray[i * 10] / 255
          gsap.to(r, {
            scale: 1 + ringIntensity * 2,
            opacity: ringIntensity * 0.5,
            duration: 0.2
          })
        })
        raf = requestAnimationFrame(update)
      }
      raf = requestAnimationFrame(update)
      return () => cancelAnimationFrame(raf)
    } else if (isListening) {
      gsap.to(orb, { scale: 1.04, duration: 0.6, ease: 'sine.inOut', yoyo: true, repeat: -1 })
      ringsRef.current.forEach((r, i) => {
        gsap.to(r, {
          scale: 1.3 + i * 0.2, opacity: 0,
          duration: 0.8 + i * 0.15, repeat: -1, ease: 'power1.out',
          delay: i * 0.2,
        })
      })
    } else {
      gsap.killTweensOf(orb)
      gsap.to(orb, { scale: 1, duration: 0.5, ease: 'elastic.out(1,0.5)' })
      ringsRef.current.forEach(r => { 
        gsap.killTweensOf(r)
        gsap.set(r, { scale: 1, opacity: 0 }) 
      })
    }

    return () => {
      gsap.killTweensOf(orb)
      ringsRef.current.forEach(r => gsap.killTweensOf(r))
    }
  }, [isSpeaking, isListening])

  const orbColor = isSpeaking
    ? 'from-emerald-500/30 via-teal-600/20 to-emerald-900/10'
    : isListening
    ? 'from-red-500/30 via-red-600/20 to-red-900/10'
    : voiceActive
    ? 'from-violet-600/30 via-purple-700/20 to-indigo-900/10'
    : 'from-indigo-600/20 via-purple-800/15 to-slate-900/10'

  const ringColor = isSpeaking ? 'border-emerald-500/30'
    : isListening ? 'border-red-500/30' : 'border-violet-500/30'

  return (
    <div className="flex flex-col items-center gap-3">
      {/* Orb */}
      <div className="relative flex items-center justify-center w-20 h-20">
        {/* Ripple rings */}
        {[0, 1, 2].map((i) => (
          <div
            key={i}
            ref={el => { if (el) ringsRef.current[i] = el }}
            className={cn('absolute inset-0 rounded-full border opacity-0', ringColor)}
          />
        ))}

        {/* Core orb */}
        <motion.div
          ref={orbRef}
          onClick={onToggle}
          whileTap={{ scale: 0.92 }}
          className={cn(
            'relative w-16 h-16 rounded-full cursor-pointer',
            'bg-gradient-to-br', orbColor,
            'border border-white/10 backdrop-blur-sm',
            'flex items-center justify-center',
            'transition-all duration-300',
            voiceActive && !isSpeaking && !isListening ? 'orb-idle' : '',
            isSpeaking ? 'orb-speaking' : '',
            isListening ? 'orb-listening' : '',
          )}
        >
          {/* Icon */}
          {isSpeaking ? (
            <div className="flex items-end gap-0.5 h-5">
              {[1,2,3,4,5].map(i => (
                <div key={i} className="wave-bar" style={{ height: `${8 + Math.random() * 8}px` }} />
              ))}
            </div>
          ) : isListening ? (
            <Mic className="w-6 h-6 text-red-400" />
          ) : voiceActive ? (
            <Volume2 className="w-6 h-6 text-violet-300" />
          ) : (
            <MicOff className="w-6 h-6 text-slate-500" />
          )}
        </motion.div>
      </div>

      {/* Status label */}
      <div className="text-center">
        <p className="text-xs font-mono font-medium" style={{
          color: isSpeaking ? '#1ce585' : isListening ? '#ff4264' : voiceActive ? '#c042ff' : '#8a8ca8'
        }}>
          {isSpeaking ? 'SPEAKING' : isListening ? 'LISTENING' : voiceActive ? 'VOICE ON' : 'VOICE OFF'}
        </p>
      </div>

      {/* Stop button when speaking */}
      {isSpeaking && (
        <motion.button
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          onClick={onStop}
          className="text-xs px-3 py-1.5 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 hover:bg-red-500/20 transition-colors"
        >
          Stop Speaking
        </motion.button>
      )}
    </div>
  )
}
