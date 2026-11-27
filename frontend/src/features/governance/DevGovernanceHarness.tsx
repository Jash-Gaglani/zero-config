/**
 * DevGovernanceHarness — only mounted in DEV at /dev/governance/:apiId
 * Lets Developer B work on all governance components without waiting for A's API page.
 */
import { Box, Divider, Group, Select, Stack, Tabs, Text, Title } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { ChangelogTab } from "./ChangelogTab";
import { OwnerSettings } from "./OwnerSettings";
import { PermissionsPanel } from "./PermissionsPanel";
import { PublishFlow } from "./PublishFlow";
import { WatchButton } from "./WatchButton";
import { _lotYieldDocMutation } from "./DevPublishHarness";

export default function DevGovernanceHarness() {
  const { apiId = "api-lot-yield" } = useParams();

  // Fake minimal ApiDetail for OwnerSettings — real data comes from API
  const fakeApi = {
    id: apiId,
    status: "ACTIVE",
    document: { name: "Lot Yield Status API" },
    primary_owner: { aid: "a1000003", name: "Elena Novak" },
    secondary_owner: { aid: "a1000004", name: "David Okafor" },
    my_role: "OWNER" as const,
    capabilities: {
      can_reassign_owners: true,
      can_deprecate: true,
      can_delete: true,
    },
  };

  return (
    <Stack gap="md">
      <Title order={3}>Dev Governance Harness — {apiId}</Title>
      <Text size="sm" c="dimmed">DEV ONLY: test governance components in isolation</Text>

      <Group>
        <WatchButton apiId={apiId} isWatching={false} watcherCount={2} />
      </Group>

      <Tabs defaultValue="permissions">
        <Tabs.List>
          <Tabs.Tab value="permissions">Permissions</Tabs.Tab>
          <Tabs.Tab value="changelog">Changelog</Tabs.Tab>
          <Tabs.Tab value="settings">Owner Settings</Tabs.Tab>
          <Tabs.Tab value="publish">Publish Flow</Tabs.Tab>
        </Tabs.List>

        <Tabs.Panel value="permissions" pt="sm">
          <PermissionsPanel apiId={apiId} />
        </Tabs.Panel>

        <Tabs.Panel value="changelog" pt="sm">
          <ChangelogTab apiId={apiId} />
        </Tabs.Panel>

        <Tabs.Panel value="settings" pt="sm">
          <OwnerSettings api={fakeApi} />
        </Tabs.Panel>

        <Tabs.Panel value="publish" pt="sm">
          <DevPublishHarnessPanel apiId={apiId} />
        </Tabs.Panel>
      </Tabs>
    </Stack>
  );
}

function DevPublishHarnessPanel({ apiId }: { apiId: string }) {
  const [opened, { open, close }] = useDisclosure(false);
  const { document, mutation } = _lotYieldDocMutation();
  return (
    <Stack>
      <Text size="sm">Opens PublishFlow with a pre-applied yield_pct removal on Lot Yield.</Text>
      <Box>
        <button onClick={open}>Open Publish Flow (breaking change)</button>
      </Box>
      <PublishFlow
        apiId={apiId}
        baseRevision={3}
        document={document}
        opened={opened}
        onClose={close}
        onPublished={(r) => { console.log("Published", r); close(); }}
      />
    </Stack>
  );
}
