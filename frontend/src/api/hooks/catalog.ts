import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { apiClient } from '../client'
import { useIdentityStore } from '../../state/identity'

export function useTree() {
  const aid = useIdentityStore((s) => s.aid)
  return useQuery({ queryKey: ['tree'], queryFn: async () => (await apiClient.get('/tree')).data, enabled: !!aid })
}

export function useApis(filters: { q?: string; project_id?: string; owner_aid?: string; watching?: boolean } = {}) {
  const aid = useIdentityStore((s) => s.aid)
  return useQuery({
    queryKey: ['apis', filters],
    queryFn: async () => (await apiClient.get('/apis', { params: filters })).data,
    enabled: !!aid,
  })
}

export function useApiDetail(apiId: string | undefined) {
  const aid = useIdentityStore((s) => s.aid)
  return useQuery({
    queryKey: ['api', apiId],
    queryFn: async () => (await apiClient.get(`/apis/${apiId}`)).data,
    enabled: !!apiId && !!aid,
  })
}

export function useEmployees() {
  // /api/employees needs no auth header (it's how the picker lists identities before one is chosen)
  return useQuery({ queryKey: ['employees'], queryFn: async () => (await apiClient.get('/employees')).data })
}

export function useMe() {
  const aid = useIdentityStore((s) => s.aid)
  return useQuery({ queryKey: ['me'], queryFn: async () => (await apiClient.get('/me')).data, enabled: !!aid })
}

export function useCreateApi() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (payload: any) => (await apiClient.post('/apis', payload)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tree'] })
      qc.invalidateQueries({ queryKey: ['apis'] })
    },
  })
}

export function useDeleteApi(apiId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (payload: { confirm_name: string; deletion_reason: string }) =>
      (await apiClient.delete(`/apis/${apiId}`, { data: payload })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tree'] })
      qc.invalidateQueries({ queryKey: ['apis'] })
      qc.invalidateQueries({ queryKey: ['api', apiId] })
    },
  })
}

export function useOrg(id: string | undefined) {
  const aid = useIdentityStore((s) => s.aid)
  return useQuery({ queryKey: ['org', id], queryFn: async () => (await apiClient.get(`/orgs/${id}`)).data, enabled: !!id && !!aid })
}
export function useTeam(id: string | undefined) {
  const aid = useIdentityStore((s) => s.aid)
  return useQuery({ queryKey: ['team', id], queryFn: async () => (await apiClient.get(`/teams/${id}`)).data, enabled: !!id && !!aid })
}
export function useProject(id: string | undefined) {
  const aid = useIdentityStore((s) => s.aid)
  return useQuery({ queryKey: ['project', id], queryFn: async () => (await apiClient.get(`/projects/${id}`)).data, enabled: !!id && !!aid })
}
