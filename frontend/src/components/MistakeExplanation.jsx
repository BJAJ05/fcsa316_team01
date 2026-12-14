import { useRef, useState } from 'react'
import { aiErrors } from '../api/aiErrors.js'
import { useAuth } from '../auth/AuthContext.js'

export default function MistakeExplanation({ submissionId, questionId }) {
  const { authFetch } = useAuth()
  const pending = useRef(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [explanation, setExplanation] = useState(null)

  async function requestExplanation() {
    if (pending.current || explanation) return
    pending.current = true
    setLoading(true)
    setError(null)
    try {
      const data = await authFetch(
        `/submissions/${submissionId}/questions/${questionId}/explain/`,
        { method: 'POST' },
      )
      setExplanation(data.explanation)
    } catch (err) {
      setError(aiErrors(err).general)
    } finally {
      pending.current = false
      setLoading(false)
    }
  }

  if (explanation) {
    return <p className="ai-explanation">{explanation}</p>
  }

  return (
    <>
      <button
        type="button"
        className="button secondary"
        disabled={loading}
        onClick={requestExplanation}
      >
        {loading ? 'Тайлбар авч байна…' : 'AI тайлбар авах'}
      </button>
      {error && <p className="alert" role="alert">{error}</p>}
    </>
  )
}
