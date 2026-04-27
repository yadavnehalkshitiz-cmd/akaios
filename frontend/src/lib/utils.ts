import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function generateId() {
  return crypto.randomUUID().replace(/-/g, '')
}

export function formatTime(iso: string) {
  return new Intl.DateTimeFormat('en', { hour: '2-digit', minute: '2-digit' }).format(new Date(iso))
}

/** Strip all XML-style tags from a string */
export function stripTags(text: string): string {
  let s = text
  s = s.replace(/<thought>[\s\S]*?<\/thought>/g, '')
  s = s.replace(/<tool_call>[\s\S]*?<\/tool_call>/g, '')
  s = s.replace(/<tool_result[^>]*>[\s\S]*?<\/tool_result>/g, '')
  s = s.replace(/<[\s\S]*?>/g, '')
  s = s.replace(/<[\s\S]*$/, '')
  return s.trim()
}

/** Extract thought content from raw model text */
export function extractThought(text: string): string | null {
  const m = text.match(/<thought>([\s\S]*?)<\/thought>/)
  if (m) return m[1].trim()
  const partial = text.match(/<thought>([\s\S]*)$/)
  if (partial) return partial[1].trim()
  return null
}

/** Get visible text from streamed full message */
export function getDisplayText(full: string): string {
  let s = full
  // 1. Remove complete special blocks (thought, tool_call, tool_result)
  s = s.replace(/<thought>[\s\S]*?<\/thought>/g, '')
  s = s.replace(/<tool_call>[\s\S]*?<\/tool_call>/g, '')
  s = s.replace(/<tool_result[^>]*>[\s\S]*?<\/tool_result>/g, '')
  
  // 2. Remove ANY other tags like <tools>, </tools>, <set_persona>, etc.
  // Use a global, non-greedy match for anything between < and >
  s = s.replace(/<[\s\S]*?>/g, '')

  // 3. Remove partial (unclosed) special blocks at the very end of a stream
  s = s.replace(/<thought>[\s\S]*$/, '')
  s = s.replace(/<tool_call>[\s\S]*$/, '')
  s = s.replace(/<tool_result[^>]*>[\s\S]*$/, '')
  s = s.replace(/<[^>]*$/, '') // Final partial tag strip
  
  return s.trim()
}
