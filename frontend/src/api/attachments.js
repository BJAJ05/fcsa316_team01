// Files attached to assignments (US-14). The backend checks the same rules again
// (MAX_FILE_SIZE_MB and validate_file() in backend/assignments/serializers.py).
const MAX_FILE_SIZE_MB = 10

// For <input type="file" accept={ACCEPTED_FILES}> and the hint under it.
export const ACCEPTED_FILES = '.pdf,.png'
export const FILE_HINT = `PDF эсвэл PNG, файл бүр ${MAX_FILE_SIZE_MB} MB хүртэл`

// The first problem among the chosen files as a message for the user, or null.
export function findFileError(files) {
  for (const file of files) {
    if (!/\.(pdf|png)$/i.test(file.name)) {
      return `"${file.name}": зөвхөн PDF эсвэл PNG файл хавсаргана уу.`
    }
    if (file.size === 0) {
      return `"${file.name}": файл хоосон байна.`
    }
    if (file.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
      return `"${file.name}": файлын хэмжээ ${MAX_FILE_SIZE_MB} MB-аас их байж болохгүй.`
    }
  }
  return null
}

// Uploads the files one by one. A failed file does not stop the others:
//   → { uploaded: [attachment, ...], failed: [{ file, error }, ...] }
export async function uploadAttachments(authFetch, assignmentId, files) {
  const uploaded = []
  const failed = []
  for (const file of files) {
    const body = new FormData()
    body.append('file', file)
    try {
      uploaded.push(
        await authFetch(`/assignments/${assignmentId}/attachments/`, { method: 'POST', body }),
      )
    } catch (error) {
      failed.push({ file, error })
    }
  }
  return { uploaded, failed }
}

// Downloading needs the access token, so a plain <a href> would get 401: fetch the file
// first, then let the browser save it under its original name.
export async function downloadAttachment(authFetch, assignmentId, attachment) {
  const blob = await authFetch(`/assignments/${assignmentId}/attachments/${attachment.id}/`, {
    responseType: 'blob',
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = attachment.name
  document.body.append(link)
  link.click()
  link.remove()
  // Not at once: some browsers start reading the URL only after the click handler ends.
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}

export function formatFileSize(bytes) {
  return bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toFixed(1)} MB`
}
