import { useState } from 'react'
import { downloadAttachment, formatFileSize } from '../api/attachments.js'
import { formErrors } from '../api/formErrors.js'
import { useAuth } from '../auth/AuthContext.js'

// US-14: an assignment's attached files, each with a download button. Students and teachers
// use it; a teacher's page also passes onDelete(attachment) to show a delete button.
export default function AttachmentList({ assignmentId, attachments, onDelete }) {
  const { authFetch } = useAuth()
  const [downloadingId, setDownloadingId] = useState(null)
  const [error, setError] = useState(null)

  async function handleDownload(attachment) {
    setDownloadingId(attachment.id)
    setError(null)
    try {
      await downloadAttachment(authFetch, assignmentId, attachment)
    } catch (err) {
      // e.g. "Хавсралт олдсонгүй." when the teacher has deleted it meanwhile
      setError(formErrors(err).general)
    } finally {
      setDownloadingId(null)
    }
  }

  return (
    <>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      <ul className="status-list">
        {attachments.map((attachment) => (
          <li className="status list-row" key={attachment.id}>
            <span className="file-name">
              {attachment.name}{' '}
              <span className="muted">({formatFileSize(attachment.size)})</span>
            </span>
            <span className="file-actions">
              <button
                type="button"
                className="button secondary"
                aria-label={`${attachment.name} файлыг татах`}
                disabled={downloadingId !== null}
                onClick={() => handleDownload(attachment)}
              >
                {downloadingId === attachment.id ? 'Татаж байна…' : 'Татах'}
              </button>
              {onDelete && (
                <button
                  type="button"
                  className="button secondary"
                  aria-label={`${attachment.name} файлыг устгах`}
                  onClick={() => onDelete(attachment)}
                >
                  Устгах
                </button>
              )}
            </span>
          </li>
        ))}
      </ul>
    </>
  )
}
