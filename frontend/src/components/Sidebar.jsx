const UNIVERSITIES = ['부산대학교', '동아대학교', '부경대학교']

const QUICK_QUESTIONS = [
  '부산 사회복지학과 수시 전형 전체 비교해줘',
  '수능최저 없는 전형만 알려줘',
  '면접 없는 교과 전형 어디야?',
  '정시 경쟁률 낮은 학교 알려줘',
  '지역인재 전형이 있는 학교는?',
  '2026년 입시 결과 경쟁률 비교해줘',
]

export default function Sidebar({ uniFilter, setUniFilter, useWeb, setUseWeb, onQuick, dbStatus }) {
  return (
    <aside className="sidebar">
      <div className="sidebar-logo">
        <span className="logo-icon">🎓</span>
        <div>
          <div className="logo-title">WelNavi Busan</div>
          <div className="logo-sub">입시 상담 AI</div>
        </div>
      </div>

      <div className="sidebar-section">
        <div className="section-label">벡터 DB 상태</div>
        <div className={`db-status ${dbStatus?.vector_docs > 0 ? 'ok' : 'warn'}`}>
          {dbStatus?.vector_docs > 0
            ? `📚 ${dbStatus.vector_docs}개 문서 로드됨`
            : '⚠️ DB 미구축'}
        </div>
      </div>

      <div className="sidebar-section">
        <div className="section-label">🏫 대학 필터</div>
        <select
          className="uni-select"
          value={uniFilter}
          onChange={e => setUniFilter(e.target.value)}
        >
          <option value="">전체 대학</option>
          {UNIVERSITIES.map(u => (
            <option key={u} value={u}>{u}</option>
          ))}
        </select>
      </div>

      <div className="sidebar-section">
        <label className="toggle-row">
          <span>🌐 웹 검색 보완</span>
          <input
            type="checkbox"
            checked={useWeb}
            onChange={e => setUseWeb(e.target.checked)}
            className="toggle"
          />
        </label>
        <p className="toggle-desc">
          {useWeb ? 'ON: 최신 정보를 웹에서 자동 보완' : 'OFF: RAG + CSV만 사용 (빠름)'}
        </p>
      </div>

      <div className="sidebar-section">
        <div className="section-label">💡 빠른 질문</div>
        <div className="quick-list">
          {QUICK_QUESTIONS.map((q, i) => (
            <button key={i} className="quick-btn" onClick={() => onQuick(q)}>
              {q}
            </button>
          ))}
        </div>
      </div>

      <div className="sidebar-footer">
        <p>⚠️ 합격을 보장하지 않습니다</p>
        <p>반드시 최신 모집요강을 직접 확인하세요</p>
      </div>
    </aside>
  )
}
