import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { Stack, Title, TextInput, Textarea, Button, Loader, Text, Card, Group, ActionIcon } from '@mantine/core'
import { useApiDetail } from '../../api/hooks/catalog'
import { PublishFlow } from '../governance/index'

export function ApiEditor() {
  const { apiId } = useParams()
  const navigate = useNavigate()
  const { data: api, isLoading } = useApiDetail(apiId)

  const [doc, setDoc] = useState<any>(null)
  const [publishOpen, setPublishOpen] = useState(false)

  useEffect(() => {
    if (api) setDoc(JSON.parse(JSON.stringify(api.document)))
  }, [api?.revision])

  if (isLoading || !doc) return <Loader />

  if (api && !api.capabilities.can_edit) {
    return <Text c="red">403 — You do not have permission to edit this API.</Text>
  }

  function updateEndpoint(idx: number, patch: any) {
    setDoc((d: any) => ({
      ...d,
      endpoints: d.endpoints.map((e: any, i: number) => (i === idx ? { ...e, ...patch } : e)),
    }))
  }

  function removeEndpoint(idx: number) {
    setDoc((d: any) => ({ ...d, endpoints: d.endpoints.filter((_: any, i: number) => i !== idx) }))
  }

  function addEndpoint() {
    setDoc((d: any) => ({
      ...d,
      endpoints: [
        ...d.endpoints,
        { id: `ep-${Date.now()}`, method: 'GET', path: '/new', summary: 'New endpoint', path_params: [], query_params: [], headers: [], responses: [{ status: 200, description: 'OK' }] },
      ],
    }))
  }

  return (
    <Stack>
      <Title order={2}>Edit {api.document.name}</Title>

      <TextInput label="Name" value={doc.name} onChange={(e) => setDoc({ ...doc, name: e.currentTarget.value })} />
      <Textarea label="Description" value={doc.description} onChange={(e) => setDoc({ ...doc, description: e.currentTarget.value })} />
      <TextInput label="Base URL" value={doc.base_url} onChange={(e) => setDoc({ ...doc, base_url: e.currentTarget.value })} />
      <TextInput label="Version" value={doc.version} onChange={(e) => setDoc({ ...doc, version: e.currentTarget.value })} />

      <Title order={4}>Endpoints</Title>
      {doc.endpoints.map((ep: any, idx: number) => (
        <Card key={ep.id} withBorder>
          <Group>
            <TextInput value={ep.method} onChange={(e) => updateEndpoint(idx, { method: e.currentTarget.value })} w={100} />
            <TextInput value={ep.path} onChange={(e) => updateEndpoint(idx, { path: e.currentTarget.value })} style={{ flex: 1 }} />
            <ActionIcon color="red" onClick={() => removeEndpoint(idx)}>✕</ActionIcon>
          </Group>
          <TextInput mt="xs" label="Summary" value={ep.summary} onChange={(e) => updateEndpoint(idx, { summary: e.currentTarget.value })} />
        </Card>
      ))}
      <Button variant="light" onClick={addEndpoint}>+ Add endpoint</Button>

      <Group>
        <Button variant="default" onClick={() => navigate(`/apis/${apiId}`)}>Discard</Button>
        <Button onClick={() => setPublishOpen(true)}>Save</Button>
      </Group>

      <PublishFlow
        apiId={api.id}
        baseRevision={api.revision}
        document={doc}
        opened={publishOpen}
        onClose={() => setPublishOpen(false)}
        onPublished={(result: any) => {
          setPublishOpen(false)
          navigate(`/apis/${apiId}`)
        }}
      />
    </Stack>
  )
}
