import {
  ActionIcon, Alert, Autocomplete, Badge, Box, Button, Checkbox, Divider,
  Group, Loader, Stack, Text, Textarea, Title, Tooltip,
} from "@mantine/core";
import { useEffect, useState } from "react";
import { notifications as mantineNotif } from "@mantine/notifications";
import { useGrant, usePermissions, useRevoke, useEmployees } from "../../api/hooks/governance";
import { IconTrash, IconAlertCircle } from "@tabler/icons-react";

const AID_RE = /^a\d{7}$/;

interface Employee { aid: string; name: string; email: string; title: string }
interface WriterOut { employee: Employee; granted_by_aid: string; granted_at: string }
interface AuditRow { id: string; actor_aid: string; actor_name: string; action: string; target_aids: string[]; created_at: string }

function timeAgo(iso: string) {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs} hr ago`;
  return `${Math.floor(hrs / 24)} days ago`;
}

function AidChip({ aid, isOwner, isInvalid }: { aid: string; isOwner?: boolean; isInvalid?: boolean }) {
  const color = isInvalid ? "red" : isOwner ? "orange" : "blue";
  return (
    <Badge size="sm" color={color} variant="light" radius="sm">
      {aid}
      {isOwner ? " (owner)" : ""}
      {isInvalid ? " (invalid)" : ""}
    </Badge>
  );
}

export function PermissionsPanel({ apiId }: { apiId: string }) {
  const { data, isLoading, error } = usePermissions(apiId);
  const { data: employeeList } = useEmployees();
  const grantMutation = useGrant(apiId);
  const revokeMutation = useRevoke(apiId);

  // Single grant
  const [singleAid, setSingleAid] = useState("");

  // Bulk grant
  const [bulkRaw, setBulkRaw] = useState("");
  const [bulkTokens, setBulkTokens] = useState<{ aid: string; kind: "valid" | "owner" | "invalid" }[]>([]);

  // Multi-select revoke
  const [selectedRevoke, setSelectedRevoke] = useState<string[]>([]);

  // Parse bulk textarea on change
  useEffect(() => {
    const tokens = bulkRaw.split(/[,;\s]+/).map((t) => t.trim().toLowerCase()).filter(Boolean);
    const seen = new Set<string>();
    const parsed: typeof bulkTokens = [];
    for (const t of tokens) {
      if (seen.has(t)) continue;
      seen.add(t);
      if (!AID_RE.test(t)) {
        parsed.push({ aid: t, kind: "invalid" });
      } else if (data && (t === data.owners[0]?.aid || t === data.owners[1]?.aid)) {
        parsed.push({ aid: t, kind: "owner" });
      } else {
        parsed.push({ aid: t, kind: "valid" });
      }
    }
    setBulkTokens(parsed);
  }, [bulkRaw, data]);

  const empOptions = (employeeList ?? []).map((e: Employee) => ({
    value: e.aid,
    label: `${e.name} (${e.aid})`,
  }));

  if (isLoading) return <Loader size="sm" />;
  if (error || !data) return <Alert color="red">Failed to load permissions</Alert>;

  const { owners, writers, audit, can_manage } = data;

  async function handleSingleGrant() {
    if (!singleAid) return;
    try {
      const res = await grantMutation.mutateAsync(singleAid);
      if (res.granted.length > 0) {
        mantineNotif.show({ color: "green", message: `Granted write to ${res.granted[0]}` });
      } else if (res.skipped_owners.length > 0) {
        mantineNotif.show({ color: "orange", message: "Already an owner — write access implicit" });
      } else if (res.already_writers.length > 0) {
        mantineNotif.show({ color: "blue", message: "Already a writer" });
      } else if (res.unknown.length > 0) {
        mantineNotif.show({ color: "red", message: `Unknown AID: ${res.unknown[0]}` });
      }
      setSingleAid("");
    } catch {
      mantineNotif.show({ color: "red", message: "Grant failed" });
    }
  }

  async function handleBulkGrant() {
    if (!bulkRaw.trim()) return;
    const tokenCount = bulkRaw.split(/[,;\s]+/).filter((t) => t.trim()).length;
    if (tokenCount > 200) {
      mantineNotif.show({ color: "red", message: "Too many AIDs (max 200). Please split into smaller batches." });
      return;
    }
    try {
      const res = await grantMutation.mutateAsync(bulkRaw);
      const parts = [];
      if (res.granted.length) parts.push(`Granted ${res.granted.length}`);
      if (res.already_writers.length) parts.push(`Already writers: ${res.already_writers.length}`);
      if (res.skipped_owners.length) parts.push(`Skipped owners: ${res.skipped_owners.length}`);
      if (res.unknown.length) parts.push(`Unknown: ${res.unknown.length}`);
      if (res.invalid_format.length) parts.push(`Invalid format: ${res.invalid_format.length}`);
      const msg = parts.join(", ");
      if (res.granted.length === 0) {
        mantineNotif.show({ color: "blue", message: `No changes. ${msg}` });
      } else {
        mantineNotif.show({ color: "green", message: msg });
      }
      setBulkRaw("");
    } catch {
      mantineNotif.show({ color: "red", message: "Grant failed" });
    }
  }

  async function handleRevoke(aid: string) {
    try {
      await revokeMutation.mutateAsync([aid]);
      mantineNotif.show({ color: "green", message: `Revoked write from ${aid}` });
    } catch {
      mantineNotif.show({ color: "red", message: "Revoke failed" });
    }
  }

  async function handleBulkRevoke() {
    if (!selectedRevoke.length) return;
    try {
      await revokeMutation.mutateAsync(selectedRevoke);
      mantineNotif.show({ color: "green", message: `Revoked ${selectedRevoke.length} writer(s)` });
      setSelectedRevoke([]);
    } catch {
      mantineNotif.show({ color: "red", message: "Bulk revoke failed" });
    }
  }

  return (
    <Stack gap="lg">
      {/* Owners */}
      <Box>
        <Title order={5} mb="xs">Owners</Title>
        <Stack gap="xs">
          {owners.map((o: Employee, i: number) => (
            <Group key={o.aid} gap="xs">
              <Badge color="violet" variant="filled" size="sm">{i === 0 ? "Primary" : "Secondary"}</Badge>
              <Text size="sm" fw={500}>{o.name}</Text>
              <Text size="sm" c="dimmed">{o.aid}</Text>
            </Group>
          ))}
        </Stack>
      </Box>

      <Divider />

      {/* Writers */}
      <Box>
        <Group justify="space-between" mb="xs">
          <Title order={5}>Writers</Title>
          {can_manage && selectedRevoke.length > 0 && (
            <Button size="xs" color="red" variant="light" onClick={handleBulkRevoke} loading={revokeMutation.isPending}>
              Revoke {selectedRevoke.length} selected
            </Button>
          )}
        </Group>

        {writers.length === 0 ? (
          <Text size="sm" c="dimmed">No writers granted yet</Text>
        ) : (
          <Stack gap="xs">
            {writers.map((w: WriterOut) => (
              <Group key={w.employee.aid} justify="space-between">
                <Group gap="xs">
                  {can_manage && (
                    <Checkbox
                      size="xs"
                      checked={selectedRevoke.includes(w.employee.aid)}
                      onChange={(e) =>
                        setSelectedRevoke((prev) =>
                          e.currentTarget.checked
                            ? [...prev, w.employee.aid]
                            : prev.filter((a) => a !== w.employee.aid)
                        )
                      }
                    />
                  )}
                  <Text size="sm" fw={500}>{w.employee.name}</Text>
                  <Text size="sm" c="dimmed">{w.employee.aid}</Text>
                  <Text size="xs" c="dimmed">granted by {w.granted_by_aid} · {timeAgo(w.granted_at)}</Text>
                </Group>
                {can_manage && (
                  <Tooltip label="Revoke write access">
                    <ActionIcon
                      size="sm"
                      color="red"
                      variant="subtle"
                      onClick={() => handleRevoke(w.employee.aid)}
                      loading={revokeMutation.isPending}
                    >
                      <IconTrash size={14} />
                    </ActionIcon>
                  </Tooltip>
                )}
              </Group>
            ))}
          </Stack>
        )}
      </Box>

      {/* Grant controls — owner only */}
      {can_manage && (
        <>
          <Divider label="Grant access" labelPosition="left" />

          {/* Single grant */}
          <Box>
            <Text size="sm" fw={500} mb={4}>Single grant</Text>
            <Group>
              <Autocomplete
                placeholder="Search employee or type AID"
                value={singleAid}
                onChange={setSingleAid}
                data={empOptions}
                style={{ flex: 1 }}
                size="sm"
              />
              <Button
                size="sm"
                onClick={handleSingleGrant}
                loading={grantMutation.isPending}
                disabled={!singleAid}
              >
                Grant
              </Button>
            </Group>
          </Box>

          {/* Bulk grant */}
          <Box>
            <Text size="sm" fw={500} mb={4}>Bulk grant</Text>
            <Textarea
              placeholder={"a1000006, a1000007\na1000008 a9999999 a1000003"}
              value={bulkRaw}
              onChange={(e) => setBulkRaw(e.currentTarget.value)}
              minRows={3}
              autosize
              size="sm"
            />
            {bulkTokens.length > 0 && (
              <Group mt="xs" gap={4} wrap="wrap">
                {bulkTokens.map((t) => (
                  <AidChip
                    key={t.aid}
                    aid={t.aid}
                    isOwner={t.kind === "owner"}
                    isInvalid={t.kind === "invalid"}
                  />
                ))}
              </Group>
            )}
            <Button
              size="sm"
              mt="xs"
              onClick={handleBulkGrant}
              loading={grantMutation.isPending}
              disabled={!bulkRaw.trim()}
            >
              Grant All
            </Button>
          </Box>
        </>
      )}

      {!can_manage && (
        <Alert color="gray" icon={<IconAlertCircle size={16} />}>
          Only owners can manage access
        </Alert>
      )}

      {/* RBAC Audit Log */}
      <Divider />
      <Box>
        <Title order={5} mb="xs">Access Audit Log</Title>
        {audit.length === 0 ? (
          <Text size="sm" c="dimmed">No audit entries yet</Text>
        ) : (
          <Stack gap={6}>
            {audit.map((row: AuditRow) => (
              <Text key={row.id} size="xs" c="dimmed">
                <Text span fw={500} c="dark">{row.actor_name}</Text>
                {" "}{row.action === "GRANT" ? "granted write to" : row.action === "REVOKE" ? "revoked from" : "reassigned owners to"}{" "}
                <Text span fw={500} c="dark">{row.target_aids.join(", ")}</Text>
                {" · "}{timeAgo(row.created_at)}
              </Text>
            ))}
          </Stack>
        )}
      </Box>
    </Stack>
  );
}
