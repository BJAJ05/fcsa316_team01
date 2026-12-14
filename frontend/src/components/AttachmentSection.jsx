import { useState } from 'react'
import {
  ACCEPTED_FILES,
  FILE_HINT,
  findFileError,
  uploadAttachments,
} from '../api/attachments.js'
import { formErrors } from '../api/formErrors.js'
import { useAuth } from '../auth/AuthContext.js'
import AttachmentList from './AttachmentList.jsx'
import FormField from './FormField.jsx'

// US-14: the teacher adds and deletes an assignment's files on its editor page. Choosing
// files uploads them at once.
export default function AttachmentSection({ assignmentId, initialAttachments }) {
  const { authFetch } = useAuth()
  const [attachments, setAttachments] = useState(initialAttachments)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState(null)
  const [deleteError, setDeleteError] = useState(null)

  async function handleChoose(event) {
    const input = event.target
    const files = [...input.files]
    input.value = '' // so the same file can be chosen again after an error
    const invalid = findFileError(files)
    setUploadError(invalid)
    if (invalid || files.length === 0) {
      return
    }
    setUploading(true)
    const { uploaded, failed } = await uploadAttachments(authFetch, assignmentId, files)
    setAttachments((current) => [...current, ...uploaded])
    setUploadError(
      failed
        .map(({ file, error }) => {
          const { fields, general } = formErrors(error)
          return `"${file.name}": ${fields.file ?? general}`
        })
        .join(' ') || null,
    )
    setUploading(false)
  }

  async function handleDelete(attachment) {
    if (!window.confirm(`"${attachment.name}" файлыг устгах уу?`)) {
      return
    }
    setDeleteError(null)
    try {
      await authFetch(`/assignments/${assignmentId}/attachments/${attachment.id}/`, {
        method: 'DELETE',
      })
      setAttachments((current) => current.filter((item) => item.id !== attachment.id))
    } catch (error) {
      setDeleteError(formErrors(error).general)
    }
  }

  return (
    <section>
      <h2>Хавсралт файл ({attachments.length})</h2>
      {deleteError && (
        <p className="alert" role="alert">
          {deleteError}
        </p>
      )}
      {attachments.length > 0 && (
        <AttachmentList
          assignmentId={assignmentId}
          attachments={attachments}
          onDelete={handleDelete}
        />
      )}
      <FormField
        label="Файл нэмэх"
        hint={uploading ? 'Байршуулж байна…' : FILE_HINT}
        error={uploadError}
      >
        <input
          type="file"
          accept={ACCEPTED_FILES}
          multiple
          disabled={uploading}
          onChange={handleChoose}
        />
      </FormField>
    </section>
  )
}
