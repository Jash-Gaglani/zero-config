import { Modal, Select, Button, Group, Badge } from '@mantine/core'
import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useIdentityStore } from '../../state/identity'
import { useEmployees } from '../../api/hooks/catalog'

const DEMO_PERSONAS = [
  { aid: 'a1000001', label: 'Priya (Reader)' },
  { aid: 'a1000002', label: 'Marcus (Writer)' },
  { aid: 'a1000003', label: 'Elena (Owner)' },
  { aid: 'a1000010', label: 'Ravi (No role)' },
]

export function IdentitySwitcher() {
  const { aid, setAid } = useIdentityStore()
  const { data: employees } = useEmployees()
  const qc = useQueryClient()
  const [pending, setPending] = useState<string | null>(null)

  const knownAids = new Set((employees ?? []).map((e: any) => e.aid))
  const needsPicker = !aid || (employees && !knownAids.has(aid))

  function pick(newAid: string) {
    setAid(newAid)
    qc.resetQueries()
  }

  return (
    <>
      <Group gap="xs">
        <Select
          placeholder="Switch employee"
          data={(employees ?? []).map((e: any) => ({ value: e.aid, label: `${e.name} (${e.aid})` }))}
          value={aid}
          onChange={(v) => v && pick(v)}
          searchable
        />
        {employees?.find((e: any) => e.aid === aid)?.persona && (
          <Badge>{employees.find((e: any) => e.aid === aid)?.persona}</Badge>
        )}
      </Group>
      <Modal opened={!!needsPicker} onClose={() => {}} withCloseButton={false} title="Pick an identity">
        <Group>
          {DEMO_PERSONAS.map((p) => (
            <Button key={p.aid} onClick={() => pick(p.aid)}>{p.label}</Button>
          ))}
        </Group>
      </Modal>
    </>
  )
}
