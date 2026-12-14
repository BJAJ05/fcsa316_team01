import { useEffect, useState } from 'react'
import { useAuth } from '../auth/AuthContext.js'
import AttachmentList from './AttachmentList.jsx'

// US-14: the files attached to an assignment, for pages that do not load the assignment
// themselves: the result page and the retry page (US-08). The material stays at hand after the
// student has submitted. Shows nothing while loading, when there are no files, or when they
// cannot be loaded (e.g. the student was removed from the class): the page works without them.
//   <AssignmentAttachments assignmentId={submission.assignment} />
export default function AssignmentAttachments({ assignmentId }) {
  const { authFetch } = useAuth()
  const [attachments, setAttachments] = useState([])

  useEffect(() => {
    let ignore = false
    authFetch(`/assignments/${assignmentId}/`)
      .then((data) => {
        if (!ignore) setAttachments(data.attachments)
      })
      .catch(() => {
        // Optional extra on these pages; the files stay hidden.
      })
    return () => {
      ignore = true
    }
  }, [authFetch, assignmentId])

  if (attachments.length === 0) {
    return null
  }
  return (
    <>
      <h2>Хавсралт файл</h2>
      <AttachmentList assignmentId={assignmentId} attachments={attachments} />
    </>
  )
}
