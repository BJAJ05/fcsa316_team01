import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { formErrors } from '../api/formErrors.js'
import { useAuth } from '../auth/AuthContext.js'
import AssignmentAttachments from '../components/AssignmentAttachments.jsx'

// US-08: the student redoes only the questions they got wrong. Each check shows which ones are
// right now; the ones still wrong can be tried again. Practice only: the saved score stays.
// US-14: the assignment's files are listed above the questions, as when it was first solved.
export default function RetryMistakesPage() {
  const { submissionId } = useParams()
  const { authFetch } = useAuth()
  const [submission, setSubmission] = useState(null)
  const [questions, setQuestions] = useState(null) // the questions of this round
  const [loadError, setLoadError] = useState(null)
  // question id → { choice: option id } (multiple choice) or { text } (fill-in)
  const [answers, setAnswers] = useState({})
  // question id → true/false after "Шалгах"; empty before
  const [results, setResults] = useState({})
  const [checkError, setCheckError] = useState(null)
  const [checking, setChecking] = useState(false)

  useEffect(() => {
    let ignore = false
    Promise.all([
      authFetch(`/submissions/${submissionId}/`),
      authFetch(`/submissions/${submissionId}/mistakes/`),
    ])
      .then(([submissionData, mistakes]) => {
        if (ignore) return
        setSubmission(submissionData)
        setQuestions(mistakes.questions)
      })
      .catch((err) => {
        // 404 for someone else's submission → "Илгээлт олдсонгүй."
        if (!ignore) setLoadError(formErrors(err).general)
      })
    return () => {
      ignore = true
    }
  }, [authFetch, submissionId])

  if (loadError) {
    return (
      <section>
        <p>
          <Link to="/student">← Миний ангиуд</Link>
        </p>
        <p className="alert" role="alert">
          {loadError}
        </p>
      </section>
    )
  }
  if (!submission || !questions) {
    return <p className="muted">Ачаалж байна…</p>
  }

  const resultLink = `/student/submissions/${submissionId}`
  const header = (
    <>
      <p>
        <Link to={resultLink}>← Үр дүн рүү буцах</Link>
      </p>
      <h1>Алдаагаа засах: {submission.assignment_title}</h1>
      <p className="muted">Энэ бол дадлага: таны хадгалсан оноо өөрчлөгдөхгүй.</p>
      <AssignmentAttachments assignmentId={submission.assignment} />
    </>
  )

  if (questions.length === 0) {
    return (
      <section>
        {header}
        <p>Алдаатай асуулт алга байна. Бүх асуултад зөв хариулсан байна.</p>
      </section>
    )
  }

  const checked = Object.keys(results).length > 0
  const stillWrong = questions.filter((q) => results[q.id] === false)
  const rightCount = questions.length - stillWrong.length

  function isAnswered(question) {
    const answer = answers[question.id]
    return question.kind === 'multiple_choice'
      ? answer?.choice !== undefined
      : Boolean(answer?.text?.trim())
  }

  function setAnswer(questionId, answer) {
    setAnswers((current) => ({ ...current, [questionId]: answer }))
  }

  async function handleCheck() {
    setChecking(true)
    setCheckError(null)
    try {
      const data = await authFetch(`/submissions/${submissionId}/retry/`, {
        method: 'POST',
        body: {
          // Unanswered questions are left out; the backend grades them as wrong.
          answers: questions.filter(isAnswered).map((q) =>
            q.kind === 'multiple_choice'
              ? { question: q.id, choice: answers[q.id].choice }
              : { question: q.id, text: answers[q.id].text },
          ),
        },
      })
      // The backend grades every original mistake; keep the results of this round's questions.
      const roundIds = new Set(questions.map((q) => q.id))
      setResults(
        Object.fromEntries(
          data.results
            .filter((result) => roundIds.has(result.question))
            .map((result) => [result.question, result.is_correct]),
        ),
      )
    } catch (error) {
      const { general, fields } = formErrors(error)
      setCheckError(general ?? Object.values(fields).join(' '))
    } finally {
      setChecking(false)
    }
  }

  function tryAgain() {
    setQuestions(stillWrong)
    setAnswers({})
    setResults({})
  }

  return (
    <section>
      {header}
      {checkError && (
        <p className="alert" role="alert">
          {checkError}
        </p>
      )}

      {questions.map((question, index) => (
        <fieldset className="field question-card" key={question.id} disabled={checked}>
          <legend className="field-label">
            Асуулт {index + 1} / {questions.length} · {question.points} оноо
          </legend>
          <p className="question-text">{question.text}</p>
          {question.kind === 'multiple_choice' ? (
            <div className="choice-list">
              {question.choices.map((choice) => (
                <label className="radio" key={choice.id}>
                  <input
                    type="radio"
                    name={`question-${question.id}`}
                    checked={answers[question.id]?.choice === choice.id}
                    onChange={() => setAnswer(question.id, { choice: choice.id })}
                  />
                  {choice.text}
                </label>
              ))}
            </div>
          ) : (
            <input
              type="text"
              aria-label={`Асуулт ${index + 1}-ийн хариулт`}
              maxLength={255}
              autoComplete="off"
              value={answers[question.id]?.text ?? ''}
              onChange={(event) => setAnswer(question.id, { text: event.target.value })}
            />
          )}
          {checked && (
            <p className={results[question.id] ? 'correct' : 'wrong'}>
              {results[question.id] ? '✓ Зөв' : '✗ Буруу'}
            </p>
          )}
        </fieldset>
      ))}

      {!checked && (
        <div className="actions">
          <button type="button" className="button" disabled={checking} onClick={handleCheck}>
            {checking ? 'Шалгаж байна…' : 'Шалгах'}
          </button>
        </div>
      )}

      {checked && (
        <div role="status">
          <p className="score">
            Зөв: <strong>{rightCount}</strong> / {questions.length}
          </p>
          {stillWrong.length > 0 ? (
            <div className="actions">
              <button type="button" className="button" onClick={tryAgain}>
                Үлдсэн {stillWrong.length} асуултыг дахин оролдох
              </button>
              <Link className="button secondary" to={resultLink}>
                Үр дүн рүү буцах
              </Link>
            </div>
          ) : (
            <>
              <p className="correct">Бүх алдаагаа заслаа!</p>
              <div className="actions">
                <Link className="button secondary" to={resultLink}>
                  Үр дүн рүү буцах
                </Link>
              </div>
            </>
          )}
        </div>
      )}
    </section>
  )
}
