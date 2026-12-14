import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { formErrors } from '../api/formErrors.js'
import { useAuth } from '../auth/AuthContext.js'
import NoteList from '../components/NoteList.jsx'

// US-09: the student's personal list of notes from every class. New notes are written on the
// class page (components/NoteSection.jsx), which links them to that class's subject.
export default function StudentNotesPage() {
  const { authFetch } = useAuth()
  const [notes, setNotes] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    let ignore = false
    authFetch('/notes/')
      .then((data) => {
        if (!ignore) setNotes(data)
      })
      .catch((err) => {
        if (!ignore) setError(formErrors(err).general)
      })
    return () => {
      ignore = true
    }
  }, [authFetch])

  return (
    <section>
      <p>
        <Link to="/student">← Миний ангиуд</Link>
      </p>
      <h1>Миний тэмдэглэл</h1>
      {error ? (
        <p className="alert" role="alert">
          {error}
        </p>
      ) : !notes ? (
        <p className="muted">Тэмдэглэлүүдийг ачаалж байна…</p>
      ) : notes.length === 0 ? (
        <p className="muted">
          Одоогоор тэмдэглэл алга. Ангийнхаа хуудсанд орж эхний тэмдэглэлээ бичээрэй.
        </p>
      ) : (
        <NoteList notes={notes} setNotes={setNotes} showClass />
      )}
    </section>
  )
}
