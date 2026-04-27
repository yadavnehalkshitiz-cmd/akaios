import { motion } from 'framer-motion'
import { useStore } from '@/store/useStore'
import { useVoice } from '@/hooks/useVoice'
import { useEffect, useRef } from 'react'

interface AriaNeuralCoreProps {
  size?: 'sm' | 'md' | 'lg'
}

export default function AriaNeuralCore({ size = 'md' }: AriaNeuralCoreProps) {
  const { isStreaming, isSpeaking } = useStore()
  const { analyser } = useVoice()
  
  const coreRef = useRef<HTMLDivElement>(null)
  const glowRef = useRef<HTMLDivElement>(null)
  
  // Audio analysis loop
  useEffect(() => {
    if (!analyser || !isSpeaking) return
    
    let raf: number
    const dataArray = new Uint8Array(analyser.frequencyBinCount)
    
    const update = () => {
      analyser.getByteFrequencyData(dataArray)
      
      // Calculate average volume
      const average = dataArray.reduce((a, b) => a + b, 0) / dataArray.length
      const intensity = Math.min(average / 128, 1) // 0 to 1
      
      if (coreRef.current) {
        const scale = 1 + intensity * 0.4
        coreRef.current.style.transform = `scale(${scale})`
      }
      
      if (glowRef.current) {
        const opacity = 0.2 + intensity * 0.6
        glowRef.current.style.opacity = opacity.toString()
        const blur = 20 + intensity * 40
        glowRef.current.style.filter = `blur(${blur}px)`
      }
      
      raf = requestAnimationFrame(update)
    }
    
    raf = requestAnimationFrame(update)
    return () => cancelAnimationFrame(raf)
  }, [analyser, isSpeaking])

  const dim = size === 'sm' ? 'w-10 h-10' : size === 'lg' ? 'w-64 h-64' : 'w-48 h-48'
  const coreDim = size === 'sm' ? 'w-5 h-5' : size === 'lg' ? 'w-28 h-28' : 'w-20 h-20'

  return (
    <div className={`relative ${dim} flex items-center justify-center pointer-events-none`}>
      {/* Outer Glow */}
      <div
        ref={glowRef}
        className="absolute inset-0 rounded-full bg-indigo-500/20 blur-3xl transition-opacity duration-300"
        style={{ opacity: 0.1 }}
      />

      {/* Rotating Ring 1 */}
      <motion.div
        className={`absolute ${coreDim} rounded-full border border-white/20`}
        animate={{ rotate: 360 }}
        transition={{ duration: 10, repeat: Infinity, ease: "linear" }}
      />

      {/* Rotating Ring 2 */}
      <motion.div
        className="absolute w-[80%] h-[80%] border border-purple-500/30 rounded-full"
        animate={{ rotate: -360 }}
        transition={{ duration: 15, repeat: Infinity, ease: "linear" }}
      />

      {/* The Core */}
      <div
        ref={coreRef}
        className={`absolute ${coreDim} rounded-full bg-gradient-to-br from-indigo-400 to-violet-600 blur-sm shadow-[0_0_20px_rgba(99,102,241,0.5)] transition-transform duration-75`}
      >
        {/* Inner Light */}
        <div className="absolute inset-0 rounded-full bg-white/20 blur-sm mix-blend-overlay" />
      </div>

      {/* Orbital Particles (Optional but cool) */}
      {[...Array(3)].map((_, i) => (
        <motion.div
          key={i}
          className="absolute w-1 h-1 bg-white rounded-full"
          animate={{
            rotate: 360,
            x: [40, 60, 40],
            opacity: [0, 1, 0],
          }}
          transition={{
            duration: 2 + i,
            repeat: Infinity,
            ease: "linear",
            delay: i * 0.5
          }}
          style={{ transformOrigin: 'center' }}
        />
      ))}
    </div>
  )
}
