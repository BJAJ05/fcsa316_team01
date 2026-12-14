import { useState } from 'react'
import { Link } from 'react-router'
import { formErrors } from '../api/formErrors.js'
import { MAX_NOTE_LENGTH } from '../api/notes.js'
import { useAuth } from '../auth/AuthContext.js'
import FormField from './FormField.jsx'

// One saved note: read it, edit its text in place, or delete it.
function NoteItem({ note, showClass, onUpdated, onDeleted }) {
  const { authFetch } = useAuth()
  const [draft, setDraft] = useState(null) // the text being edited, or null when reading
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  function showError(err) {
    const { fields, general } = formErrors(err)
    setError(fields.body ?? general)
  }

  async function handleSave(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const updated = await authFetch(`/notes/${note.id}/`, {
        method: 'PATCH',
        body: { body: draft },
      })
      setDraft(null)
      onUpdated(updated)
    } catch (err) {
      showError(err)
    } finally {
      setBusy(false)
    }
  }

  async function handleDelete() {
    if (!window.confirm('Энэ тэмдэглэлийг устгах уу?')) {
      return
    }
    setBusy(true)
    setError(null)
    try {
      await authFetch(`/notes/${note.id}/`, { method: 'DELETE' })
      onDeleted(note.id)
    } catch (err) {
      showError(err)
      setBusy(false)
    }
  }

  return (
    <li className="card">
      {showClass && (
        <span>
          <strong>{note.subject}</strong> ·{' '}
          <Link to={`/student/classes/${note.classroom}`}>{note.classroom_name}</Link>
        </span>
      )}
      {draft === null ? (
        <>
          <p className="note-body">{note.body}</p>
          {error && (
            <p className="alert" role="alert">
              {error}
            </p>
          )}
          <div className="list-row">
            <span className="muted">
              Шинэчилсэн: {new Date(note.updated_at).toLocaleString('mn-MN')}
            </span>
            <span className="note-actions">
              <button
                type="button"
                className="button secondary"
                disabled={busy}
                onClick={() => {
                  setError(null)
                  setDraft(note.body)
                }}
              >
                Засах
              </button>
              <button
                type="button"
                className="button secondary"
                disabled={busy}
                onClick={handleDelete}
              >
                Устгах
              </button>
            </span>
          </div>
        </>
      ) : (
        <form className="form" onSubmit={handleSave}>
          <FormField label="Тэмдэглэл засах" error={error}>
            <textarea
              rows={5}
              maxLength={MAX_NOTE_LENGTH}
              required
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
            />
          </FormField>
          <div className="note-actions">
            <button type="submit" className="button" disabled={busy}>
              {busy ? 'Хадгалж байна…' : 'Хадгалах'}
            </button>
            <button
              type="button"
              className="button secondary"
              disabled={busy}
              onClick={() => {
                setError(null)
                setDraft(null)
              }}
            >
              Болих
            </button>
          </div>
        </form>
      )}
    </li>
  )
}

// US-09: the student's saved notes, last changed first (the same order as the backend).
// `setNotes` is the state setter of the component that loaded them.
//
//   <NoteList notes={notes} setNotes={setNotes} showClass />
export default function NoteList({ notes, setNotes, showClass = false }) {
  return (
    <ul className="card-list note-list">
      {notes.map((note) => (
        <NoteItem
          key={note.id}
          note={note}
          showClass={showClass}
          onUpdated={(updated) =>
            setNotes((current) => [updated, ...current.filter((item) => item.id !== updated.id)])
          }
          onDeleted={(id) => setNotes((current) => current.filter((item) => item.id !== id))}
        />
      ))}
    </ul>
  )
}
