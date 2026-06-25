const API_URL = import.meta.env.VITE_API_URL || ''

/**
 * POST /api/chat — SSE 스트리밍
 * onTool(name, query): 도구 호출 시작 콜백
 * onToken(text): 토큰 수신 콜백
 * returns Promise<void>
 */
export async function streamChat({ message, universityFilter, useWebSearch, onTool, onToken, onError }) {
  const res = await fetch(`${API_URL}/api/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      message,
      university_filter: universityFilter || null,
      use_web_search: useWebSearch,
    }),
  })

  if (!res.ok) {
    throw new Error(`서버 오류: ${res.status}`)
  }

  const reader  = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer    = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop()

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue
      try {
        const data = JSON.parse(line.slice(6))
        if (data.type === 'tool_start') {
          onTool?.(data.name, data.query)
        } else if (data.type === 'token') {
          onToken?.(data.content)
        } else if (data.type === 'error') {
          onError?.(data.message)
        }
      } catch {
        // 불완전한 JSON 무시
      }
    }
  }
}

export async function fetchHealth() {
  const res = await fetch(`${API_URL}/api/health`)
  return res.json()
}
