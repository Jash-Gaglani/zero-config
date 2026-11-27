import { Accordion, Badge, Table, Text, Title, Stack, CopyButton, Button, Code } from '@mantine/core'
import { TryItButton } from '../tester/index'

const METHOD_COLORS: Record<string, string> = {
  GET: 'blue', POST: 'green', PUT: 'orange', PATCH: 'yellow', DELETE: 'red',
}

function FieldTable({ fields }: { fields: any[] }) {
  if (!fields?.length) return <Text size="sm" c="dimmed">None</Text>
  return (
    <Table>
      <Table.Thead>
        <Table.Tr><Table.Th>Name</Table.Th><Table.Th>Type</Table.Th><Table.Th>Required</Table.Th><Table.Th>Description</Table.Th></Table.Tr>
      </Table.Thead>
      <Table.Tbody>
        {fields.map((f: any) => (
          <Table.Tr key={f.name}>
            <Table.Td>{f.name}</Table.Td>
            <Table.Td>{f.type}{f.items_type ? `<${f.items_type}>` : ''}</Table.Td>
            <Table.Td>{f.required ? 'Yes' : 'No'}</Table.Td>
            <Table.Td>{f.description}</Table.Td>
          </Table.Tr>
        ))}
      </Table.Tbody>
    </Table>
  )
}

export function DocsTab({ document, apiId }: { document: any; apiId: string }) {
  return (
    <Stack>
      <Text>{document.description}</Text>
      <Text size="sm">
        Base URL: <Code>{document.base_url}</Code>{' '}
        <CopyButton value={document.base_url}>
          {({ copied, copy }) => <Button size="xs" variant="subtle" onClick={copy}>{copied ? 'Copied' : 'Copy'}</Button>}
        </CopyButton>
      </Text>
      <Text size="sm">Version: {document.version}</Text>

      <Title order={5}>Auth</Title>
      <Text size="sm">
        Type: {document.auth.type}
        {document.auth.header_name ? ` · Header: ${document.auth.header_name}` : ''}
      </Text>
      <Text size="sm" c="dimmed">{document.auth.description}</Text>

      <Title order={5}>Endpoints</Title>
      <Accordion>
        {document.endpoints.map((ep: any) => (
          <Accordion.Item key={ep.id} value={ep.id}>
            <Accordion.Control>
              <Badge color={METHOD_COLORS[ep.method] ?? 'gray'} mr="sm">{ep.method}</Badge>
              <Code>{ep.path}</Code> — {ep.summary}
            </Accordion.Control>
            <Accordion.Panel>
              <Stack>
                <Text size="sm" c="dimmed">{ep.description}</Text>

                <Text fw={600} size="sm">Path params</Text>
                <FieldTable fields={ep.path_params} />

                <Text fw={600} size="sm">Query params</Text>
                <FieldTable fields={ep.query_params} />

                {ep.request && (
                  <>
                    <Text fw={600} size="sm">Request body ({ep.request.content_type})</Text>
                    <FieldTable fields={ep.request.fields} />
                  </>
                )}

                <Text fw={600} size="sm">Responses</Text>
                {ep.responses.map((r: any) => (
                  <div key={r.status}>
                    <Badge>{r.status}</Badge> {r.description}
                    {r.body && <FieldTable fields={r.body.fields} />}
                  </div>
                ))}

                <TryItButton apiId={apiId} endpointId={ep.id} />
              </Stack>
            </Accordion.Panel>
          </Accordion.Item>
        ))}
      </Accordion>
    </Stack>
  )
}
