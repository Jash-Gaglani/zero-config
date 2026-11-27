import { useState } from 'react'
import { Title, TextInput, Card, Text, Button, SimpleGrid, Badge, Stack, Group, Loader } from '@mantine/core'
import { useNavigate } from 'react-router-dom'
import { useApis, useMe } from '../../api/hooks/catalog'

function ApiCard({ api }: { api: any }) {
  const navigate = useNavigate()
  return (
    <Card withBorder shadow="sm" padding="md" onClick={() => navigate(`/apis/${api.id}`)} style={{ cursor: 'pointer' }}>
      <Group justify="space-between" mb="xs">
        <Text fw={600}>{api.name}</Text>
        <Badge color={api.status === 'DEPRECATED' ? 'yellow' : 'green'}>{api.status}</Badge>
      </Group>
      <Text size="sm" c="dimmed">
        {api.version} · {api.endpoint_count} endpoint{api.endpoint_count === 1 ? '' : 's'}
      </Text>
      <Group gap="xs" mt="xs">
        {api.content_types.map((ct: string) => (
          <Badge key={ct} size="xs" variant="outline">
            {ct.includes('xml') ? 'XML' : 'JSON'}
          </Badge>
        ))}
      </Group>
      <Text size="xs" c="dimmed" mt="xs">
        Updated by {api.updated_by_aid}
      </Text>
    </Card>
  )
}

export function Dashboard() {
  const [q, setQ] = useState('')
  const navigate = useNavigate()
  const { data: me } = useMe()
  const { data: searchResults, isLoading: searchLoading } = useApis(q.length >= 2 ? { q } : {})
  const { data: watchlist, isLoading: watchlistLoading } = useApis({ watching: true })
  const { data: all, isLoading: allLoading } = useApis()

  const recentlyUpdated = [...(all ?? [])]
    .sort((a: any, b: any) => (a.updated_at < b.updated_at ? 1 : -1))
    .slice(0, 6)

  return (
    <Stack gap="xl">
      <Group justify="space-between">
        <Title order={2}>Dashboard</Title>
        <Button onClick={() => navigate('/apis/new')}>+ Create New API</Button>
      </Group>

      <TextInput
        placeholder="Search APIs by name..."
        value={q}
        onChange={(e) => setQ(e.currentTarget.value)}
        size="md"
      />

      {q.length >= 2 && (
        <section>
          <Title order={4} mb="sm">
            Search results
          </Title>
          {searchLoading && <Loader size="sm" />}
          {!searchLoading && (searchResults ?? []).length === 0 && <Text c="dimmed">No APIs match "{q}".</Text>}
          <SimpleGrid cols={{ base: 1, sm: 2, lg: 3 }}>
            {(searchResults ?? []).map((api: any) => (
              <ApiCard key={api.id} api={api} />
            ))}
          </SimpleGrid>
        </section>
      )}

      <section>
        <Title order={4} mb="sm">
          My Watchlist
        </Title>
        {watchlistLoading && <Loader size="sm" />}
        {!watchlistLoading && (watchlist ?? []).length === 0 && (
          <Text c="dimmed">You're not watching any APIs yet. Click Watch on an API page.</Text>
        )}
        <SimpleGrid cols={{ base: 1, sm: 2, lg: 3 }}>
          {(watchlist ?? []).map((api: any) => (
            <ApiCard key={api.id} api={api} />
          ))}
        </SimpleGrid>
      </section>

      <section>
        <Title order={4} mb="sm">
          Recently Updated
        </Title>
        {allLoading && <Loader size="sm" />}
        <SimpleGrid cols={{ base: 1, sm: 2, lg: 3 }}>
          {recentlyUpdated.map((api: any) => (
            <ApiCard key={api.id} api={api} />
          ))}
        </SimpleGrid>
      </section>

      {me && (
        <section>
          <Title order={4} mb="sm">
            APIs I own or can write
          </Title>
          <Text size="sm" c="dimmed">
            {me.owned_api_ids.length} owned · {me.writable_api_ids.length} writable
          </Text>
        </section>
      )}
    </Stack>
  )
}
