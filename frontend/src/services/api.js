const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export async function checkHealth() {
  const response = await fetch(`${API_BASE_URL}/health`)
  if (!response.ok) {
    throw new Error('Backend health check failed.')
  }
  return response.json()
}

export async function analyzeXray(file) {
  const formData = new FormData()
  formData.append('file', file)

  let response
  try {
    response = await fetch(`${API_BASE_URL}/predict`, {
      method: 'POST',
      body: formData,
    })
  } catch {
    throw new Error(
      'Unable to reach the analysis backend. Verify that the FastAPI server is running on port 8000.'
    )
  }

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    const message =
      payload?.detail ||
      `Analysis request failed with status ${response.status}.`
    throw new Error(message)
  }

  return payload
}
