import ReactMarkdown from 'react-markdown'

export default function MessageBubble({ role, content, tools }) {
  const isUser = role === 'user'

  return (
    <div className={`bubble-wrap ${isUser ? 'user' : 'assistant'}`}>
      <div className="bubble-avatar">{isUser ? '👤' : '🎓'}</div>
      <div className="bubble-body">
        {tools && tools.length > 0 && (
          <div className="tool-chips">
            {tools.map((t, i) => (
              <span key={i} className={`chip ${t.name === 'search_rag' ? 'chip-rag' : 'chip-web'}`}>
                {t.name === 'search_rag' ? '📄 RAG' : '🌐 웹'}
                <span className="chip-query">{t.query}</span>
              </span>
            ))}
          </div>
        )}
        <div className={`bubble ${isUser ? 'bubble-user' : 'bubble-assistant'}`}>
          {isUser ? (
            <p>{content}</p>
          ) : (
            <ReactMarkdown>{content || '...'}</ReactMarkdown>
          )}
        </div>
      </div>
    </div>
  )
}
