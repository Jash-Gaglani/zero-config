import { lazy, Suspense } from 'react'
import { createBrowserRouter } from 'react-router-dom'
import { AppShell } from './AppShell'
import { Dashboard } from '../features/catalog/Dashboard'
import { OrgPage } from '../features/catalog/OrgPage'
import { TeamPage } from '../features/catalog/TeamPage'
import { ProjectPage } from '../features/catalog/ProjectPage'
import { ApiPage } from '../features/catalog/ApiPage'
import { CreateApiWizard } from '../features/catalog/CreateApiWizard'
import { ApiEditor } from '../features/catalog/ApiEditor'

// Developer C — tester page (stub until C delivers)
const TesterPage = () => <div>Live Tester (Developer C)</div>

// Developer B — dev harness (DEV only)
const DevGovernanceHarness = lazy(() => import('../features/governance/DevGovernanceHarness'))

export const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <Dashboard /> },
      { path: 'orgs/:id', element: <OrgPage /> },
      { path: 'teams/:id', element: <TeamPage /> },
      { path: 'projects/:id', element: <ProjectPage /> },
      { path: 'apis/new', element: <CreateApiWizard /> },
      { path: 'apis/:apiId', element: <ApiPage /> },
      { path: 'apis/:apiId/edit', element: <ApiEditor /> },
      { path: 'tester', element: <TesterPage /> },
      // Dev-only harness — B's governance components in isolation
      ...(import.meta.env.DEV
        ? [{ path: 'dev/governance/:apiId', element: <Suspense fallback={null}><DevGovernanceHarness /></Suspense> }]
        : []),
    ],
  },
])
