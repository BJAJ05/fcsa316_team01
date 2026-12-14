import { formErrors } from './formErrors.js'

export function aiErrors(error) {
  const message = {
    502: 'AI хариуг боловсруулах боломжгүй байна. Дахин оролдоно уу.',
    503: 'AI үйлчилгээ одоогоор боломжгүй байна.',
    504: 'AI хариу өгөх хугацаа хэтэрлээ. Дахин оролдоно уу.',
  }[error.status]
  return message ? { fields: {}, general: message } : formErrors(error)
}
