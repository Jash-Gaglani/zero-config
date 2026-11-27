import { useParams, Link, useNavigate } from 'react-router-dom'
import { Title, Card, Text, Stack, Loader, Group, Button, Badge } from '@mantine/core'
import { useProject } from '../../api/hooks/catalog'
import { Breadcrumbs } from './Breadcrumbs'

export function ProjectPage() {
  const { id } = useParams()
  const { data, isLoading, isError } = useProject(id)
  const navigate = useNavigate()

  if (isLoading) return <Loader />
  if (isError || !data) return <Text c="red">Failed to load project.</Text>

  return (
    <Stack>
      <Breadcrumbs items={[{ label: data.name }]} />
      <Group justify="space-between">
        <Title order={2}>{data.name}</Title>
        <Button onClick={() => navigate(`/apis/new?projectId=${id}`)}>+ Create New API here</Button>
      </Group>
      <Text c="dimmed">{data.description}</Text>
      {data.children.length === 0 && <Text c="dimmed">No APIs yet.</Text>}
      {data.children.map((api: any) => (
        <Card key={api.id} withBorder component={Link} to={`/apis/${api.id}`}>
          <Group justify="space-between">
            <div>
              <Text fw={600}>{api.name}</Text>
              <Text size="sm" c="dimmed">
                {api.version} · Owners {api.primary_owner_aid} / {api.secondary_owner_aid}
              </Text>
            </div>
            <Badge color={api.status === 'DEPRECATED' ? 'yellow' : 'green'}>{api.status}</Badge>
          </Group>
        </Card>
      ))}
    </Stack>
  )
}
