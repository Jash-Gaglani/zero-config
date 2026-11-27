import { useParams, useSearchParams, useNavigate } from 'react-router-dom'
import { Title, Badge, Group, Text, Tabs, Loader, Button, Stack, Anchor } from '@mantine/core'
import { useApiDetail } from '../../api/hooks/catalog'
import { Breadcrumbs } from './Breadcrumbs'
import { DocsTab } from './DocsTab'
import { DangerZone } from './DangerZone'
import { WatchButton, ChangelogTab, PermissionsPanel, OwnerSettings } from '../governance/index'

export function ApiPage() {
  const { apiId } = useParams()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const { data: api, isLoading, isError, error } = useApiDetail(apiId)

  const tab = params.get('tab') ?? 'docs'

  if (isLoading) return <Loader />

  if (isError) {
    const status = (error as any)?.status
    if (status === 410) {
      const tombstone = (error as any)?.details
      return (
        <Stack>
          <Title order={2}>API Deleted</Title>
          <Text>
            This API was deleted by {tombstone?.deleted_by_aid} on {tombstone?.deleted_at}.
          </Text>
          <Text>Reason: {tombstone?.deletion_reason}</Text>
          <Anchor onClick={() => navigate(`/apis/${apiId}?tab=changelog`)}>View changelog</Anchor>
        </Stack>
      )
    }
    return <Text c="red">Failed to load API.</Text>
  }

  if (!api) return null

  return (
    <Stack>
      <Breadcrumbs
        items={[
          { label: api.hierarchy.org_name, href: `/orgs/${api.hierarchy.org_id}` },
          { label: api.hierarchy.team_name, href: `/teams/${api.hierarchy.team_id}` },
          { label: api.hierarchy.project_name, href: `/projects/${api.hierarchy.project_id}` },
          { label: api.document.name },
        ]}
      />

      <Group justify="space-between">
        <Group>
          <Title order={2}>{api.document.name}</Title>
          <Badge color={api.status === 'DEPRECATED' ? 'yellow' : api.status === 'DELETED' ? 'red' : 'green'}>{api.status}</Badge>
          <Badge variant="outline">Your role: {api.my_role}</Badge>
        </Group>
        <Group>
          <WatchButton apiId={api.id} isWatching={api.capabilities.is_watching} watcherCount={api.watcher_count} />
          {api.capabilities.can_edit && <Button onClick={() => navigate(`/apis/${api.id}/edit`)}>Edit</Button>}
        </Group>
      </Group>

      {api.status === 'DEPRECATED' && (
        <Text c="yellow.8">Deprecated: {api.deprecation_note}</Text>
      )}

      <Group gap="xl">
        <Text size="sm">
          Primary Owner: <b>{api.primary_owner.aid}</b> ({api.primary_owner.name})
        </Text>
        <Text size="sm">
          Secondary Owner: <b>{api.secondary_owner.aid}</b> ({api.secondary_owner.name})
        </Text>
        <Text size="sm">Version: {api.document.version}</Text>
        <Text size="sm">
          Updated: {api.updated_at} by {api.updated_by_aid}
        </Text>
      </Group>

      <Tabs value={tab} onChange={(v) => setParams({ tab: v ?? 'docs' })}>
        <Tabs.List>
          <Tabs.Tab value="docs">Docs</Tabs.Tab>
          <Tabs.Tab value="changelog">Changelog</Tabs.Tab>
          <Tabs.Tab value="permissions">Permissions</Tabs.Tab>
          <Tabs.Tab value="settings">Settings</Tabs.Tab>
        </Tabs.List>

        <Tabs.Panel value="docs" pt="md">
          <DocsTab document={api.document} apiId={api.id} />
        </Tabs.Panel>
        <Tabs.Panel value="changelog" pt="md">
          <ChangelogTab apiId={api.id} />
        </Tabs.Panel>
        <Tabs.Panel value="permissions" pt="md">
          <PermissionsPanel apiId={api.id} />
        </Tabs.Panel>
        <Tabs.Panel value="settings" pt="md">
          <Stack>
            <OwnerSettings api={api} />
            {api.capabilities.can_delete && <DangerZone api={api} />}
          </Stack>
        </Tabs.Panel>
      </Tabs>
    </Stack>
  )
}
