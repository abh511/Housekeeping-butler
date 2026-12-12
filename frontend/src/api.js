// Every call the board makes to the back end.

async function request(method, path, body) {
  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new Error("Can't reach the server. Check your connection and try again.")
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new Error(errorMessage(data, response.status))
  return data
}

function errorMessage(data, status) {
  const detail = data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg // FastAPI validation errors
  return `Something went wrong on the server (error ${status}). Try again.`
}

export const api = {
  rooms: () => request('GET', '/rooms'),
  cleaners: () => request('GET', '/cleaners'),
  reviewQueue: () => request('GET', '/guest-requests?status=needs_review'),
  checkOut: (number) => request('POST', `/rooms/${number}/check-out`),
  checkIn: (number, guestName) => request('POST', `/rooms/${number}/check-in`, { guest_name: guestName || null }),
  assign: (taskId, assignee) => request('PATCH', `/tasks/${taskId}`, { assignee }),
  completeTask: (taskId) => request('POST', `/tasks/${taskId}/complete`),
  dismissNote: (noteId) => request('DELETE', `/notes/${noteId}`),
  submitGuestRequest: (message, roomNumber) =>
    request('POST', '/guest-requests', { message, room_number: roomNumber || null }),
  resolveGuestRequest: (id, body) => request('POST', `/guest-requests/${id}/resolve`, body),
}
