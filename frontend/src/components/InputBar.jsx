import { useState } from 'react'

export default function InputBar({ onSend, isLoading }) {
  const [text, setText] = useState('')

  const handleSubmit = (e) => {
    e.preventDefault()
    const msg = text.trim()
    if (!msg || isLoading) return
    onSend(msg)
    setText('')
  }

  const handleKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      handleSubmit(e)
    }
  }

  return (
    <form className="input-bar" onSubmit={handleSubmit}>
      <textarea
        className="input-textarea"
        value={text}
        onChange={e => setText(e.target.value)}
        onKeyDown={handleKey}
        placeholder="질문을 입력하세요 (Enter로 전송, Shift+Enter로 줄바꿈)"
        rows={2}
        disabled={isLoading}
      />
      <button
        type="submit"
        className="send-btn"
        disabled={isLoading || !text.trim()}
      >
        {isLoading ? '⏳' : '전송 →'}
      </button>
    </form>
  )
}
