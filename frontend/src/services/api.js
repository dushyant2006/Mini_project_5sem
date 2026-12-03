
import axios from 'axios'

const api = axios.create({
  baseURL: '/api/v2',
  timeout: 30000,
})

export const checkHealth = async () =>
  (await api.get('/health')).data

export const startScan = async (repositoryUrl, maxComparisons = 5) =>
  (await api.post('/analyze', {
    repository_url: repositoryUrl,
    offline: false,
    max_comparisons: maxComparisons,
  })).data

export const getScan = async (id) =>
  (await api.get(`/scans/${id}`)).data

export const getScans = async () => {
  const scans = []
  let offset = 0

  while (true) {
    const { data } = await api.get('/scans', {
      params: { limit: 100, offset },
    })

    const page = data.scans || []
    scans.push(...page)
    offset += page.length

    if (!page.length || offset >= data.total) {
      return { ...data, scans }
    }
  }
}

export const cancelScan = async (id) =>
  (await api.post(`/scans/${id}/cancel`)).data

export const deleteScan = async (id) =>
  (await api.delete(`/scans/${id}`)).data

export const getErrorMessage = (error) => {
  const detail = error.response?.data?.detail

  if (typeof detail === 'string') return detail
  if (detail?.message) return detail.message

  if (Array.isArray(detail)) {
    return detail.map(item => item.msg).join(', ')
  }

  return error.message || 'Something went wrong.'
}

export const generateAIRemediation = async (id, index, token) =>
  (await api.post(
    `/scans/${id}/ai-remediation/${index}`,
    {},
    {
      timeout: 90000,
      headers: {
        'X-CodeDrift-Admin': token,
      },
    }
  )).data



export const getCurrentUser = async () =>
  (await api.get('/auth/me')).data

export const logoutUser = async () =>
  (await api.post('/auth/logout')).data
