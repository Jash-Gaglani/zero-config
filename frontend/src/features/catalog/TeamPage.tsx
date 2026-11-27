import { useParams, Link } from 'react-router-dom'
import { Title, Card, Text, Stack, Loader } from '@mantine/core'
import { useTeam } from '../../api/hooks/catalog'
import { Breadcrumbs } from './Breadcrumbs'

export function TeamPage() {
  const { id } = useParams()
  const { data, isLoading, isError } = useTeam(id)

  if (isLoading) return <Loader />
  if (isError || !data) return <Text c="red">Failed to load team.</Text>

  return (
    <Stack>
      <Breadcrumbs items={[{ label: data.name }]} />
      <Title order={2}>{data.name}</Title>
      <Text c="dimmed">{data.description}</Text>
      <Text size="sm" c="dimmed">
        {data.children.length} project{data.children.length === 1 ? '' : 's'}
      </Text>
      {data.children.map((child: any) => (
        <Card key={child.id} withBorder component={Link} to={`/projects/${child.id}`}>
          {child.name}
        </Card>
      ))}
    </Stack>
  )
}
