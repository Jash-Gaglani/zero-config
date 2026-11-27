import { useState } from 'react'
import { NavLink, Loader, Text, TextInput, Badge } from '@mantine/core'
import { useNavigate, useLocation } from 'react-router-dom'
import { useTree } from '../../api/hooks/catalog'

export function SidebarTree() {
  const { data: orgs, isLoading, isError, refetch } = useTree()
  const [filter, setFilter] = useState('')
  const navigate = useNavigate()
  const location = useLocation()

  if (isLoading) return <Loader size="sm" />
  if (isError) {
    return (
      <Text size="sm" c="red">
        Failed to load tree.{' '}
        <a onClick={() => refetch()} style={{ cursor: 'pointer' }}>
          Retry
        </a>
      </Text>
    )
  }
  if (!orgs || orgs.length === 0) return <Text size="sm">No data</Text>

  const q = filter.trim().toLowerCase()

  function matches(name: string) {
    return !q || name.toLowerCase().includes(q)
  }

  return (
    <div>
      <TextInput
        placeholder="Filter tree"
        value={filter}
        onChange={(e) => setFilter(e.currentTarget.value)}
        mb="sm"
        size="xs"
      />
      {orgs.map((org: any) => {
        const teams = org.teams.filter(
          (t: any) =>
            matches(org.name) ||
            matches(t.name) ||
            t.projects.some((p: any) => matches(p.name) || p.apis.some((a: any) => matches(a.name)))
        )
        if (q && teams.length === 0 && !matches(org.name)) return null
        return (
          <NavLink key={org.id} label={org.name} defaultOpened childrenOffset={12}>
            {org.teams.map((team: any) => (
              <NavLink key={team.id} label={team.name} defaultOpened childrenOffset={12}>
                {team.projects.map((project: any) => (
                  <NavLink
                    key={project.id}
                    label={project.name}
                    defaultOpened
                    childrenOffset={12}
                    active={location.pathname === `/projects/${project.id}`}
                    onClick={() => navigate(`/projects/${project.id}`)}
                  >
                    {project.apis.map((api: any) => (
                      <NavLink
                        key={api.id}
                        label={
                          <span>
                            {api.status === 'DEPRECATED' ? <s>{api.name}</s> : api.name}{' '}
                            <Badge size="xs" variant="light">
                              {api.version}
                            </Badge>
                          </span>
                        }
                        active={location.pathname === `/apis/${api.id}`}
                        onClick={() => navigate(`/apis/${api.id}`)}
                      />
                    ))}
                  </NavLink>
                ))}
              </NavLink>
            ))}
          </NavLink>
        )
      })}
    </div>
  )
}
