import { useRef, useState } from 'react'
import { aiErrors } from '../api/aiErrors.js'
import { useAuth } from '../auth/AuthContext.js'
import FormField from './FormField.jsx'
import QuestionForm from './QuestionForm.jsx'

export default function AIQuestionGenerator({ assignmentId, onCreated }) {
  const { authFetch } = useAuth()
  const nextDraftId = useRef(0)
  const pending = useRef(false)
  const [drafts, setDrafts] = useState([])
  const [loading, setLoading] = useState(false)
  const [errors, setErrors] = useState({ fields: {} })

  async function handleGenerate(event) {
    event.preventDefault()
    if (pending.current) return
    const values = new FormData(event.currentTarget)
    pending.current = true
    setLoading(true)
    setErrors({ fields: {} })
    try {
      const { questions } = await authFetch(`/assignments/${assignmentId}/generate-questions/`, {
        method: 'POST',
        body: {
          topic: values.get('topic').trim(),
          kind: values.get('kind'),
          difficulty: values.get('difficulty'),
          count: Number(values.get('count')),
        },
      })
      const generated = questions.map((question) => ({ id: nextDraftId.current++, question }))
      setDrafts((current) => [...current, ...generated])
    } catch (error) {
      setErrors(aiErrors(error))
    } finally {
      pending.current = false
      setLoading(false)
    }
  }

  function removeDraft(id) {
    setDrafts((current) => current.filter((draft) => draft.id !== id))
  }

  return (
    <section>
      <h2>AI ашиглан асуулт үүсгэх</h2>
      <p className="hint">
        Зөвхөн сургалтын сэдэв оруулна уу. AI алдаа гаргаж болзошгүй тул хадгалахаасаа өмнө
        асуулт болон зөв хариултыг нягтлаарай.
      </p>
      <form className="form" onSubmit={handleGenerate}>
        {errors.general && <p className="alert" role="alert">{errors.general}</p>}
        <FormField label="Сэдэв" error={errors.fields.topic}>
          <input name="topic" type="text" maxLength={200} required />
        </FormField>
        <FormField label="Асуултын төрөл" error={errors.fields.kind}>
          <select name="kind">
            <option value="multiple_choice">Олон сонголттой</option>
            <option value="fill_in">Нөхөх</option>
          </select>
        </FormField>
        <FormField label="Түвшин" error={errors.fields.difficulty}>
          <select name="difficulty" defaultValue="medium">
            <option value="easy">Хялбар</option>
            <option value="medium">Дунд</option>
            <option value="hard">Ахисан</option>
          </select>
        </FormField>
        <FormField label="Асуултын тоо" error={errors.fields.count}>
          <input name="count" type="number" min={1} max={3} defaultValue={1} required />
        </FormField>
        <p>
          <button type="submit" className="button secondary" disabled={loading}>
            {loading ? 'Ноорог үүсгэж байна…' : 'Ноорог үүсгэх'}
          </button>
        </p>
      </form>
      {drafts.map(({ id, question }) => (
        <QuestionForm
          key={id}
          assignmentId={assignmentId}
          draft={question}
          onDiscard={() => removeDraft(id)}
          onCreated={(created) => {
            onCreated(created)
            removeDraft(id)
          }}
        />
      ))}
    </section>
  )
}
