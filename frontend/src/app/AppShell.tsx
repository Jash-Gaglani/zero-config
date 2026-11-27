import { useState } from 'react'
import { AppShell as MantineAppShell, Group, Title, Burger } from '@mantine/core'
import { Outlet } from 'react-router-dom'
import { IdentitySwitcher } from '../features/identity/IdentitySwitcher'
import { ChatLauncher } from '../features/ai/index'
import { NotificationBell } from '../features/governance/index'
import { SidebarTree } from '../features/catalog/SidebarTree'

export function AppShell() {
  const [navbarOpened, setNavbarOpened] = useState(true)

  return (
    <MantineAppShell header={{ height: 60 }} navbar={{ width: 280, breakpoint: 'sm', collapsed: { mobile: !navbarOpened, desktop: !navbarOpened } }}>
      <MantineAppShell.Header>
        <Group justify="space-between" px="md" h="100%">
          <Group gap={0}>
            <Burger opened={navbarOpened} onClick={() => setNavbarOpened(!navbarOpened)} size="sm" />
            <Title order={4} ml="md">API Toolkit</Title>
          </Group>
          <Group>
            <IdentitySwitcher />
            <ChatLauncher />
            <NotificationBell />
          </Group>
        </Group>
      </MantineAppShell.Header>
      <MantineAppShell.Navbar p="md">
        <SidebarTree />
      </MantineAppShell.Navbar>
      <MantineAppShell.Main p="md">
        <Outlet />
      </MantineAppShell.Main>
    </MantineAppShell>
  )
}
