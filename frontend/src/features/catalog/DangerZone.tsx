import { useState } from 'react'
import { Button, Modal, TextInput, Textarea, Text, Stack, Alert } from '@mantine/core'
import { useNavigate } from 'react-router-dom'
import { notifications } from '@mantine/notifications'
import { useDeleteApi } from '../../api/hooks/catalog'
import { ApiRequestError } from '../../api/client'

export function DangerZone({ api }: { api: any }) {
  const [opened, setOpened] = useState(false)
  const [confirmName, setConfirmName] = useState('')
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const navigate = useNavigate()
  const deleteApi = useDeleteApi(api.id)

  const nameMatches = confirmName === api.document.name
  const reasonValid = reason.trim().length >= 10
  const canDelete = nameMatches && reasonValid

  async function handleDelete() {
    setError(null)
    try {
      const result = await deleteApi.mutateAsync({ confirm_name: confirmName, deletion_reason: reason })
      notifications.show({ message: `API deleted, ${result.notified_count} notified` })
      setOpened(false)
      navigate(`/projects/${api.hierarchy.project_id}`)
    } catch (e) {
      setError(e instanceof ApiRequestError ? e.message : 'Failed to delete API')
    }
  }

  return (
    <div>
      <Text fw={700} c="red" mb="xs">Danger zone</Text>
      <Button color="red" variant="outline" onClick={() => setOpened(true)}>
        Delete API
      </Button>

      <Modal opened={opened} onClose={() => setOpened(false)} title="Delete API">
        <Stack>
          <Text size="sm">
            {api.watcher_count} employee{api.watcher_count === 1 ? '' : 's'} are watching this API.
          </Text>
          <Alert color="red">
            A Critical alert will be sent to {api.watcher_count} watchers and the co-owner. This cannot be suppressed.
          </Alert>
          <Text size="sm">
            Type the exact API name (<b>{api.document.name}</b>) to confirm:
          </Text>
          <TextInput value={confirmName} onChange={(e) => setConfirmName(e.currentTarget.value)} />
          <Textarea
            label="Deletion reason"
            description={`${reason.length}/500 (minimum 10)`}
            value={reason}
            onChange={(e) => setReason(e.currentTarget.value)}
            minRows={3}
          />
          {error && <Alert color="red">{error}</Alert>}
          <Button color="red" disabled={!canDelete} loading={deleteApi.isPending} onClick={handleDelete}>
            Delete API
          </Button>
        </Stack>
      </Modal>
    </div>
  )
}
