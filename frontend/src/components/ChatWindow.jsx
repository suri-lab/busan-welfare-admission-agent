import { useEffect, useRef } from 'react'
import MessageBubble from './MessageBubble.jsx'

export default function ChatWindow({ messages, isLoading }) {
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  if (messages.length === 0) {
    return (
      <div className="chat-empty">
        <div className="empty-icon">🎓</div>
        <h2>WelNavi Busan</h2>
        <p>부산권 사회복지·상담 계열 입시 상담 AI</p>
        <p className="empty-sub">왼쪽 빠른 질문 버튼을 누르거나 아래에 질문을 입력하세요</p>
      </div>
    )
  }

  return (
    <div className="chat-window">
      {messages.map((msg, i) => (
        <MessageBubble
          key={i}
          role={msg.role}
          content={msg.content}
          tools={msg.tools}
        />
      ))}
      {isLoading && (
        <div className="bubble-wrap assistant">
          <div className="bubble-avatar">🎓</div>
          <div className="bubble-body">
            <div className="bubble bubble-assistant loading-dots">
              <span /><span /><span />
            </div>
          </div>
        </div>
      )}
      <div ref={bottomRef} />
    </div>
  )
}
