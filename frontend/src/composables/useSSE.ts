/**
 * SSE 流式接收 composable
 */
import { ref } from 'vue'
import { useAuthStore } from '@/stores/auth'

export interface SSECallbacks {
  onToken?: (token: string) => void
  onStatus?: (status: any) => void
  onSources?: (sources: any[]) => void
  onFollowUp?: (questions: string[]) => void
  onDone?: (data: any) => void
  onError?: (error: string) => void
}

export function useSSE() {
  const isStreaming = ref(false)
  const abortController = ref<AbortController | null>(null)

  async function sendMessage(
    message: string,
    sessionId: string | null,
    kbId: number | null,
    callbacks: SSECallbacks
  ) {
    const auth = useAuthStore()
    isStreaming.value = true

    abortController.value = new AbortController()

    try {
      const resp = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${auth.token}`,
        },
        body: JSON.stringify({
          message,
          session_id: sessionId,
          kb_id: kbId,
        }),
        signal: abortController.value.signal,
      })

      if (!resp.ok) {
        const err = await resp.json()
        callbacks.onError?.(err.detail || '请求失败')
        return
      }

      const reader = resp.body?.getReader()
      if (!reader) return

      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const dataStr = line.slice(6).trim()
          if (dataStr === '[DONE]') continue

          try {
            const event = JSON.parse(dataStr)
            switch (event.type) {
              case 'token':
                callbacks.onToken?.(event.content)
                // 等待下一帧渲染，实现逐字流式效果
                await new Promise(r => requestAnimationFrame(r))
                break
              case 'status':
                callbacks.onStatus?.(event)
                break
              case 'sources':
                callbacks.onSources?.(event.items || [])
                break
              case 'followup':
                callbacks.onFollowUp?.(event.questions || [])
                break
              case 'done':
                callbacks.onDone?.(event)
                break
              case 'error':
                callbacks.onError?.(event.content)
                break
            }
          } catch {
            // 忽略解析错误
          }
        }
      }
    } catch (e: any) {
      if (e.name !== 'AbortError') {
        callbacks.onError?.(e.message || '网络错误')
      }
    } finally {
      isStreaming.value = false
    }
  }

  function abort() {
    abortController.value?.abort()
    isStreaming.value = false
  }

  return { isStreaming, sendMessage, abort }
}
