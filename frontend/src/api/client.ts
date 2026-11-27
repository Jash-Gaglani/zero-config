import axios from 'axios'
import { useIdentityStore } from '../state/identity'

export interface ApiError {
  code: string
  message: string
  details: Record<string, any>
}

export class ApiRequestError extends Error {
  code: string
  details: Record<string, any>
  status: number
  constructor(status: number, err: ApiError) {
    super(err.message)
    this.code = err.code
    this.details = err.details
    this.status = status
  }
}

export const apiClient = axios.create({ baseURL: '/api' })

apiClient.interceptors.request.use((config) => {
  const aid = useIdentityStore.getState().aid
  if (aid) {
    config.headers['X-Employee-AID'] = aid
  }
  return config
})

apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.data?.error) {
      throw new ApiRequestError(err.response.status, err.response.data.error)
    }
    throw err
  }
)
