import {
  Alert, Autocomplete, Box, Button, Divider, Group, Modal, Stack, Text, Textarea, Title,
} from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { useState } from "react";
import { notifications } from "@mantine/notifications";
import { IconAlertTriangle } from "@tabler/icons-react";
import { useDeprecate, useEmployees, useReassignOwners } from "../../api/hooks/governance";

interface ApiDetail {
  id: string;
  status: string;
  document: { name: string };
  primary_owner: { aid: string; name: string };
  secondary_owner: { aid: string; name: string };
  my_role: string;
  capabilities: {
    can_reassign_owners: boolean;
    can_deprecate: boolean;
    can_delete: boolean;
  };
}

export function OwnerSettings({ api }: { api: ApiDetail }) {
  const { data: employeeList } = useEmployees();
  const reassignMutation = useReassignOwners(api.id);
  const deprecateMutation = useDeprecate(api.id);

  // Reassign state
  const [newPrimary, setNewPrimary] = useState(api.primary_owner.aid);
  const [newSecondary, setNewSecondary] = useState(api.secondary_owner.aid);
  const [reassignNote, setReassignNote] = useState("");
  const [confirmSelf, { open: openSelf, close: closeSelf }] = useDisclosure(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  // Deprecate state
  const [deprecateNote, setDeprecateNote] = useState("");
  const [confirmDeprecate, { open: openDep, close: closeDep }] = useDisclosure(false);

  const empOptions = (employeeList ?? []).map((e: any) => ({
    value: e.aid,
    label: `${e.name} (${e.aid})`,
  }));

  const isSelfRemoval =
    api.my_role === "OWNER" &&
    newPrimary !== api.primary_owner.aid &&
    newSecondary !== api.secondary_owner.aid;

  async function doReassign() {
    setFieldErrors({});
    closeSelf();
    try {
      await reassignMutation.mutateAsync({
        primary_owner_aid: newPrimary,
        secondary_owner_aid: newSecondary,
        note: reassignNote,
      });
      notifications.show({ color: "green", message: "Owners reassigned successfully" });
    } catch (err: any) {
      const code = err?.apiError?.code;
      if (code === "VALIDATION") {
        const issues: { path: string; message: string }[] = err?.apiError?.details?.issues ?? [];
        const errs: Record<string, string> = {};
        for (const i of issues) errs[i.path] = i.message;
        setFieldErrors(errs);
      } else {
        notifications.show({ color: "red", message: err?.message ?? "Reassign failed" });
      }
    }
  }

  function handleReassignClick() {
    if (isSelfRemoval) {
      openSelf();
    } else {
      doReassign();
    }
  }

  async function doDeprecate() {
    closeDep();
    try {
      await deprecateMutation.mutateAsync(deprecateNote);
      notifications.show({ color: "orange", message: "API deprecated" });
    } catch (err: any) {
      notifications.show({ color: "red", message: err?.message ?? "Deprecation failed" });
    }
  }

  if (!api.capabilities.can_reassign_owners && !api.capabilities.can_deprecate) {
    return null;
  }

  return (
    <Stack gap="lg">
      {/* Owner Reassignment */}
      {api.capabilities.can_reassign_owners && (
        <Box>
          <Title order={5} mb="sm">Reassign Owners</Title>
          <Stack gap="sm">
            <Autocomplete
              label="Primary Owner"
              value={newPrimary}
              onChange={setNewPrimary}
              data={empOptions}
              error={fieldErrors["primary_owner_aid"]}
              size="sm"
            />
            <Autocomplete
              label="Secondary Owner"
              value={newSecondary}
              onChange={setNewSecondary}
              data={empOptions}
              error={fieldErrors["secondary_owner_aid"]}
              size="sm"
            />
            {newPrimary === newSecondary && newPrimary && (
              <Alert color="red" p="xs">
                <Text size="xs">Primary and secondary owner must differ</Text>
              </Alert>
            )}
            <Textarea
              label="Note (optional)"
              placeholder="Reason for ownership transfer"
              value={reassignNote}
              onChange={(e) => setReassignNote(e.currentTarget.value)}
              size="sm"
            />
            <Button
              size="sm"
              onClick={handleReassignClick}
              loading={reassignMutation.isPending}
              disabled={!newPrimary || !newSecondary || newPrimary === newSecondary}
            >
              Reassign Owners
            </Button>
          </Stack>
        </Box>
      )}

      {/* Self-removal confirm */}
      <Modal
        opened={confirmSelf}
        onClose={closeSelf}
        title="Confirm ownership transfer"
        size="sm"
      >
        <Alert color="orange" icon={<IconAlertTriangle size={16} />} mb="md">
          <Text size="sm" fw={600}>You will lose owner rights after saving.</Text>
          <Text size="sm">As neither primary nor secondary owner you will only have Writer access.</Text>
        </Alert>
        <Group justify="flex-end">
          <Button variant="default" onClick={closeSelf}>Cancel</Button>
          <Button color="orange" onClick={doReassign}>Confirm Transfer</Button>
        </Group>
      </Modal>

      {/* Deprecation */}
      {api.capabilities.can_deprecate && api.status === "ACTIVE" && (
        <>
          <Divider />
          <Box>
            <Title order={5} mb="sm">Deprecate API</Title>
            <Text size="sm" c="dimmed" mb="sm">
              Marks the API as deprecated. Watchers and owners receive a Governance alert.
            </Text>
            <Textarea
              label="Deprecation Note"
              placeholder="Reason for deprecation and migration guidance"
              value={deprecateNote}
              onChange={(e) => setDeprecateNote(e.currentTarget.value)}
              minRows={2}
              size="sm"
            />
            <Button
              mt="sm"
              size="sm"
              color="orange"
              variant="outline"
              onClick={openDep}
              disabled={!deprecateNote.trim()}
              loading={deprecateMutation.isPending}
            >
              Deprecate API
            </Button>
          </Box>

          <Modal opened={confirmDeprecate} onClose={closeDep} title="Confirm deprecation" size="sm">
            <Text size="sm" mb="md">
              Are you sure you want to deprecate <strong>{api.document.name}</strong>?
              This will notify all watchers.
            </Text>
            <Group justify="flex-end">
              <Button variant="default" onClick={closeDep}>Cancel</Button>
              <Button color="orange" onClick={doDeprecate}>Deprecate</Button>
            </Group>
          </Modal>
        </>
      )}
    </Stack>
  );
}
