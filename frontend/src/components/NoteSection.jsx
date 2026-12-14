import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { formErrors } from '../api/formErrors.js'
import { MAX_NOTE_LENGTH } from '../api/notes.js'
import { useAuth } from '../auth/AuthContext.js'
import FormField from './FormField.jsx'
import NoteList from './NoteList.jsx'

// US-09: write a private note on the subject of one class, and see the ones already saved.
// Used on the student's class page:  <NoteSection classroom={classroom} />
export default function NoteSection({ classroom }) {
  const { authFetch } = useAuth()
  const [notes, setNotes] = useState([])
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState(null)
  const [body, setBody] = useState('')
  const [errors, setErrors] = useState({ fields: {} })
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    let ignore = false
    authFetch(`/notes/?classroom=${classroom.id}`)
      .then((data) => {
        if (!ignore) setNotes(data)
      })
      .catch((err) => {
        if (!ignore) setListError(formErrors(err).general)
      })
      .finally(() => {
        if (!ignore) setLoading(false)
      })
    return () => {
      ignore = true
    }
  }, [authFetch, classroom.id])

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setSaved(false)
    setErrors({ fields: {} })
    try {
      const note = await authFetch('/notes/', {
        method: 'POST',
        body: { classroom: classroom.id, body },
      })
      setNotes((current) => [note, ...current])
      setBody('')
      setSaved(true)
    } catch (err) {
      setErrors(formErrors(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section>
      <h2>Миний тэмдэглэл</h2>
      <form className="form" onSubmit={handleSubmit}>
        {errors.general && (
          <p className="alert" role="alert">
            {errors.general}
          </p>
        )}
        <FormField
          label={`"${classroom.subject}" сэдвийн тэмдэглэл`}
          hint="Зөвхөн танд харагдана"
          error={errors.fields.body}
        >
          {/* Read-only while saving, so text typed meanwhile is not cleared with the saved note. */}
          <textarea
            name="body"
            rows={5}
            maxLength={MAX_NOTE_LENGTH}
            required
            readOnly={saving}
            value={body}
            onChange={(event) => {
              setBody(event.target.value)
              setSaved(false)
            }}
          />
        </FormField>
        <div className="note-actions">
          <button type="submit" className="button" disabled={saving || loading}>
            {saving ? 'Хадгалж байна…' : 'Хадгалах'}
          </button>
          <Link to="/student/notes">Бүх тэмдэглэл</Link>
        </div>
        {saved && (
          <p className="status ok" role="status">
            <span>Тэмдэглэл хадгалагдлаа.</span>
          </p>
        )}
      </form>

      {listError ? (
        <p className="alert" role="alert">
          {listError}
        </p>
      ) : loading ? (
        <p className="muted">Тэмдэглэлүүдийг ачаалж байна…</p>
      ) : notes.length === 0 ? (
        <p className="muted">Энэ сэдвээр одоогоор тэмдэглэл алга.</p>
      ) : (
        <NoteList notes={notes} setNotes={setNotes} />
      )}
    </section>
  )
}
