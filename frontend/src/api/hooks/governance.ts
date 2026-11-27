import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiClient } from '../client'

// ---------------------------------------------------------------------------
// Permissions
// ---------------------------------------------------------------------------

export function usePermissions(apiId: string) {
  return useQuery({
    queryKey: ['permissions', apiId],
    queryFn: () => apiClient.get(`/apis/${apiId}/permissions`).then((r) => r.data),
    enabled: !!apiId,
  })
}

export function useGrant(apiId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (aids_raw: string) =>
      apiClient.post(`/apis/${apiId}/permissions/grant`, { aids_raw }).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['permissions', apiId] })
      qc.invalidateQueries({ queryKey: ['api', apiId] })
      qc.invalidateQueries({ queryKey: ['notifications'] })
    },
  })
}

export function useRevoke(apiId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (aids: string[]) =>
      apiClient.post(`/apis/${apiId}/permissions/revoke`, { aids }).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['permissions', apiId] })
      qc.invalidateQueries({ queryKey: ['api', apiId] })
      qc.invalidateQueries({ queryKey: ['notifications'] })
    },
  })
}

// ---------------------------------------------------------------------------
// Watch
// ---------------------------------------------------------------------------

export function useWatch(apiId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (watching: boolean) =>
      watching
        ? apiClient.put(`/apis/${apiId}/watch`).then((r) => r.data)
        : apiClient.delete(`/apis/${apiId}/watch`).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['api', apiId] })
      qc.invalidateQueries({ queryKey: ['watchlist'] })
    },
  })
}

// ---------------------------------------------------------------------------
// Changelog
// ---------------------------------------------------------------------------

export function useChangelog(apiId: string) {
  return useQuery({
    queryKey: ['changelog', apiId],
    queryFn: () => apiClient.get(`/apis/${apiId}/changelog`).then((r) => r.data),
    enabled: !!apiId,
  })
}

// ---------------------------------------------------------------------------
// Notifications
// ---------------------------------------------------------------------------

export function useNotifications(opts?: { unreadOnly?: boolean }) {
  return useQuery({
    queryKey: ['notifications'],
    queryFn: () =>
      apiClient
        .get('/notifications', { params: { unread_only: opts?.unreadOnly ?? false, limit: 50 } })
        .then((r) => r.data),
    refetchInterval: 5_000,
  })
}

export function useMarkRead() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => apiClient.post(`/notifications/${id}/read`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  })
}

export function useMarkAllRead() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiClient.post('/notifications/read-all'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  })
}

// ---------------------------------------------------------------------------
// Update: Preview + Commit
// ---------------------------------------------------------------------------

export function useUpdatePreview(apiId: string) {
  return useMutation({
    mutationFn: (body: { base_revision: number; document: unknown }) =>
      apiClient.post(`/apis/${apiId}/update/preview`, body).then((r) => r.data),
  })
}

export function useUpdateCommit(apiId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { base_revision: number; document: unknown; verification: unknown }) =>
      apiClient.post(`/apis/${apiId}/update/commit`, body).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['api', apiId] })
      qc.invalidateQueries({ queryKey: ['changelog', apiId] })
      qc.invalidateQueries({ queryKey: ['tree'] })
      qc.invalidateQueries({ queryKey: ['notifications'] })
    },
  })
}

// ---------------------------------------------------------------------------
// Owners
// ---------------------------------------------------------------------------

export function useReassignOwners(apiId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { primary_owner_aid: string; secondary_owner_aid: string; note?: string }) =>
      apiClient.put(`/apis/${apiId}/owners`, body).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['api', apiId] })
      qc.invalidateQueries({ queryKey: ['permissions', apiId] })
      qc.invalidateQueries({ queryKey: ['changelog', apiId] })
      qc.invalidateQueries({ queryKey: ['notifications'] })
    },
  })
}

// ---------------------------------------------------------------------------
// Deprecation
// ---------------------------------------------------------------------------

export function useDeprecate(apiId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (note: string) =>
      apiClient.post(`/apis/${apiId}/deprecate`, { note }).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['api', apiId] })
      qc.invalidateQueries({ queryKey: ['changelog', apiId] })
      qc.invalidateQueries({ queryKey: ['tree'] })
      qc.invalidateQueries({ queryKey: ['notifications'] })
    },
  })
}

// ---------------------------------------------------------------------------
// Employees (for autocomplete)
// ---------------------------------------------------------------------------

export function useEmployees() {
  return useQuery({
    queryKey: ['employees'],
    queryFn: () => apiClient.get('/employees').then((r) => r.data),
    staleTime: 60_000,
  })
}
