import { useState } from 'react'
import { useSearchParams, useNavigate } from 'react-router-dom'
import {
  Stepper, Button, Group, TextInput, Textarea, Select, Stack, Title, Alert, ActionIcon, Card,
} from '@mantine/core'
import { useTree, useEmployees, useMe, useCreateApi } from '../../api/hooks/catalog'
import { ApiRequestError } from '../../api/client'

const AUTH_TYPES = [
  { value: 'none', label: 'None' },
  { value: 'api_key', label: 'API Key' },
  { value: 'bearer', label: 'Bearer Token' },
  { value: 'basic', label: 'Basic Auth' },
]

const DEFAULT_HEADER_NAME: Record<string, string> = {
  api_key: 'X-API-Key',
  bearer: 'Authorization',
  basic: 'Authorization',
  none: '',
}

function slugify(name: string) {
  return name.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '')
}

interface EndpointDraft {
  id: string
  method: string
  path: string
  summary: string
  pathParams: string[]
  requestFields: { name: string; type: string; required: boolean }[]
}

export function CreateApiWizard() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [error, setError] = useState<string | null>(null)

  const { data: tree } = useTree()
  const { data: employees } = useEmployees()
  const { data: me } = useMe()
  const createApi = useCreateApi()

  const [orgId, setOrgId] = useState<string | null>(null)
  const [teamId, setTeamId] = useState<string | null>(null)
  const [projectId, setProjectId] = useState<string | null>(params.get('projectId'))

  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [baseUrl, setBaseUrl] = useState('')
  const [version, setVersion] = useState('v1.0')

  const [primaryOwner, setPrimaryOwner] = useState<string | null>(me?.employee?.aid ?? null)
  const [secondaryOwner, setSecondaryOwner] = useState<string | null>(null)

  const [authType, setAuthType] = useState('none')
  const [headerName, setHeaderName] = useState('')
  const [authDescription, setAuthDescription] = useState('')
  const [authExample, setAuthExample] = useState('')

  const [endpoints, setEndpoints] = useState<EndpointDraft[]>([
    { id: `ep-${Date.now()}`, method: 'GET', path: '/', summary: '', pathParams: [], requestFields: [] },
  ])

  const orgs = tree ?? []
  const teams = orgs.find((o: any) => o.id === orgId)?.teams ?? []
  const projects = teams.find((t: any) => t.id === teamId)?.projects ?? []

  function useEchoMock() {
    const slug = slugify(name || 'new-api')
    setBaseUrl(`http://localhost:8000/mock/echo/${slug}`)
  }

  function addEndpoint() {
    setEndpoints((eps) => [
      ...eps,
      { id: `ep-${Date.now()}-${eps.length}`, method: 'GET', path: '/', summary: '', pathParams: [], requestFields: [] },
    ])
  }

  function removeEndpoint(idx: number) {
    setEndpoints((eps) => eps.filter((_, i) => i !== idx))
  }

  function updateEndpoint(idx: number, patch: Partial<EndpointDraft>) {
    setEndpoints((eps) => eps.map((e, i) => (i === idx ? { ...e, ...patch } : e)))
  }

  async function submit() {
    setError(null)
    const document = {
      name,
      description,
      base_url: baseUrl,
      version,
      auth: { type: authType, header_name: headerName || null, description: authDescription, example_value: authExample || null },
      endpoints: endpoints.map((e) => {
        const tokens = Array.from(e.path.matchAll(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g)).map((m) => m[1])
        return {
          id: e.id,
          method: e.method,
          path: e.path,
          summary: e.summary || e.path,
          description: '',
          path_params: tokens.map((t) => ({ name: t, type: 'string', required: true })),
          query_params: [],
          headers: [],
          request:
            e.method === 'GET' || e.method === 'DELETE' || e.requestFields.length === 0
              ? null
              : { content_type: 'application/json', fields: e.requestFields },
          responses: [{ status: 200, description: 'OK' }],
        }
      }),
    }

    try {
      const result = await createApi.mutateAsync({
        project_id: projectId,
        document,
        primary_owner_aid: primaryOwner,
        secondary_owner_aid: secondaryOwner,
      })
      navigate(`/apis/${result.id}`)
    } catch (e) {
      if (e instanceof ApiRequestError) {
        if (e.details?.issues?.length) {
          setError(e.details.issues.map((i: any) => `${i.path}: ${i.message}`).join('; '))
        } else {
          setError(e.message)
        }
      } else {
        setError('Unexpected error creating API')
      }
    }
  }

  return (
    <Stack>
      <Title order={2}>Create New API</Title>
      {error && (
        <Alert color="red" title="Could not create API">
          {error}
        </Alert>
      )}
      <Stepper active={step} onStepClick={setStep}>
        <Stepper.Step label="Location">
          <Stack maw={400}>
            <Select label="Org" data={orgs.map((o: any) => ({ value: o.id, label: o.name }))} value={orgId} onChange={(v) => { setOrgId(v); setTeamId(null); setProjectId(null) }} />
            <Select label="Team" data={teams.map((t: any) => ({ value: t.id, label: t.name }))} value={teamId} onChange={(v) => { setTeamId(v); setProjectId(null) }} disabled={!orgId} />
            <Select label="Project" data={projects.map((p: any) => ({ value: p.id, label: p.name }))} value={projectId} onChange={setProjectId} disabled={!teamId} />
          </Stack>
        </Stepper.Step>

        <Stepper.Step label="Basics">
          <Stack maw={500}>
            <TextInput label="Name" value={name} onChange={(e) => setName(e.currentTarget.value)} required />
            <Textarea label="Description" value={description} onChange={(e) => setDescription(e.currentTarget.value)} />
            <Group align="end">
              <TextInput label="Base URL" value={baseUrl} onChange={(e) => setBaseUrl(e.currentTarget.value)} required style={{ flex: 1 }} />
              <Button variant="light" onClick={useEchoMock}>
                Use echo mock
              </Button>
            </Group>
            <TextInput label="Initial version" value={version} onChange={(e) => setVersion(e.currentTarget.value)} required />
          </Stack>
        </Stepper.Step>

        <Stepper.Step label="Ownership">
          <Stack maw={400}>
            <Select
              label="Primary owner"
              data={(employees ?? []).map((e: any) => ({ value: e.aid, label: `${e.name} (${e.aid})` }))}
              value={primaryOwner}
              onChange={setPrimaryOwner}
            />
            <Select
              label="Secondary owner"
              data={(employees ?? []).map((e: any) => ({ value: e.aid, label: `${e.name} (${e.aid})` }))}
              value={secondaryOwner}
              onChange={setSecondaryOwner}
              error={secondaryOwner && secondaryOwner === primaryOwner ? 'Must differ from primary owner' : null}
              required
            />
          </Stack>
        </Stepper.Step>

        <Stepper.Step label="Auth">
          <Stack maw={400}>
            <Select
              label="Auth type"
              data={AUTH_TYPES}
              value={authType}
              onChange={(v) => {
                setAuthType(v!)
                setHeaderName(DEFAULT_HEADER_NAME[v!] ?? '')
              }}
            />
            {authType !== 'none' && <TextInput label="Header name" value={headerName} onChange={(e) => setHeaderName(e.currentTarget.value)} />}
            <Textarea label="How to obtain credentials" value={authDescription} onChange={(e) => setAuthDescription(e.currentTarget.value)} />
            {authType !== 'none' && <TextInput label="Example value (used by tester/edge cases)" value={authExample} onChange={(e) => setAuthExample(e.currentTarget.value)} />}
          </Stack>
        </Stepper.Step>

        <Stepper.Step label="Endpoints">
          <Stack>
            {endpoints.map((ep, idx) => (
              <Card key={ep.id} withBorder>
                <Group align="end">
                  <Select data={['GET', 'POST', 'PUT', 'PATCH', 'DELETE']} value={ep.method} onChange={(v) => updateEndpoint(idx, { method: v! })} w={120} />
                  <TextInput placeholder="/lots/{lot_id}" value={ep.path} onChange={(e) => updateEndpoint(idx, { path: e.currentTarget.value })} style={{ flex: 1 }} />
                  <ActionIcon color="red" onClick={() => removeEndpoint(idx)} disabled={endpoints.length === 1}>
                    ✕
                  </ActionIcon>
                </Group>
                <TextInput mt="xs" placeholder="Summary" value={ep.summary} onChange={(e) => updateEndpoint(idx, { summary: e.currentTarget.value })} />
              </Card>
            ))}
            <Button variant="light" onClick={addEndpoint}>
              + Add endpoint
            </Button>
          </Stack>
        </Stepper.Step>

        <Stepper.Completed>
          <Stack>
            <Title order={4}>Review</Title>
            <Card withBorder>
              <div>Name: {name}</div>
              <div>Version: {version}</div>
              <div>Base URL: {baseUrl}</div>
              <div>Owners: {primaryOwner} / {secondaryOwner}</div>
              <div>Endpoints: {endpoints.length}</div>
            </Card>
            <Button onClick={submit} loading={createApi.isPending} disabled={!projectId || !name || !baseUrl || !secondaryOwner}>
              Create API
            </Button>
          </Stack>
        </Stepper.Completed>
      </Stepper>

      <Group justify="space-between" mt="md">
        <Button variant="default" onClick={() => setStep((s) => Math.max(0, s - 1))} disabled={step === 0}>
          Back
        </Button>
        <Button onClick={() => setStep((s) => Math.min(5, s + 1))} disabled={step === 5}>
          Next
        </Button>
      </Group>
    </Stack>
  )
}
