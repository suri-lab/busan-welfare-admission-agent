import { useState, useEffect } from 'react'
import Sidebar from './components/Sidebar.jsx'
import ChatWindow from './components/ChatWindow.jsx'
import InputBar from './components/InputBar.jsx'
import { streamChat, fetchHealth } from './api.js'

export default function App() {
  const [messages,   setMessages]   = useState([])
  const [isLoading,  setIsLoading]  = useState(false)
  const [uniFilter,  setUniFilter]  = useState('')
  const [useWeb,     setUseWeb]     = useState(true)
  const [dbStatus,   setDbStatus]   = useState(null)

  useEffect(() => {
    fetchHealth().then(setDbStatus).catch(() => setDbStatus(null))
  }, [])

  const handleSend = async (message) => {
    if (isLoading) return
    setIsLoading(true)

    // 사용자 메시지 추가
    const userMsg = { role: 'user', content: message }
    // 어시스턴트 빈 버블 추가 (스트리밍 대상)
    const asstMsg = { role: 'assistant', content: '', tools: [] }
    setMessages(prev => [...prev, userMsg, asstMsg])

    try {
      await streamChat({
        message,
        universityFilter: uniFilter || null,
        useWebSearch: useWeb,
        onTool: (name, query) => {
          setMessages(prev => {
            const msgs  = [...prev]
            const last  = msgs[msgs.length - 1]
            msgs[msgs.length - 1] = {
              ...last,
              tools: [...(last.tools || []), { name, query }],
            }
            return msgs
          })
        },
        onToken: (text) => {
          setMessages(prev => {
            const msgs  = [...prev]
            const last  = msgs[msgs.length - 1]
            msgs[msgs.length - 1] = { ...last, content: last.content + text }
            return msgs
          })
        },
        onError: (msg) => {
          setMessages(prev => {
            const msgs  = [...prev]
            msgs[msgs.length - 1] = { role: 'assistant', content: `❌ 오류: ${msg}`, tools: [] }
            return msgs
          })
        },
      })
    } catch (e) {
      setMessages(prev => {
        const msgs  = [...prev]
        msgs[msgs.length - 1] = { role: 'assistant', content: `❌ 연결 오류: ${e.message}`, tools: [] }
        return msgs
      })
    } finally {
      setIsLoading(false)
    }
  }

  const handleQuick = (q) => handleSend(q)

  return (
    <div className="app-layout">
      <Sidebar
        uniFilter={uniFilter}
        setUniFilter={setUniFilter}
        useWeb={useWeb}
        setUseWeb={setUseWeb}
        onQuick={handleQuick}
        dbStatus={dbStatus}
      />
      <main className="main-area">
        <header className="main-header">
          <h1>WelNavi Busan <span className="header-sub">부산 입시 상담 AI</span></h1>
          {uniFilter && <span className="filter-badge">필터: {uniFilter}</span>}
        </header>
        <ChatWindow messages={messages} isLoading={isLoading} />
        <InputBar onSend={handleSend} isLoading={isLoading} />
      </main>
    </div>
  )
}
