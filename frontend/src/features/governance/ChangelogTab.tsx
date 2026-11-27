import {
  Accordion, Alert, Badge, Box, Collapse, Divider, Group, Loader,
  ScrollArea, Stack, Text, ThemeIcon,
} from "@mantine/core";
import { useState } from "react";
import { IconAlertTriangle, IconCheck, IconClock, IconInfoCircle } from "@tabler/icons-react";
import { useChangelog } from "../../api/hooks/governance";

interface DiffItem {
  severity: "CRITICAL" | "STANDARD" | "SILENT";
  kind: string;
  location: string;
  message: string;
  before?: string | null;
  after?: string | null;
}

interface ChangelogEntry {
  id: string;
  revision: number;
  event_type: string;
  version_from: string | null;
  version_to: string | null;
  detected_severity: string | null;
  severity: string | null;
  severity_overridden: boolean;
  diff_summary: string;
  diff_items: DiffItem[];
  change_note: string;
  alert_sent: boolean;
  recipient_count: number;
  suppression_reason: string | null;
  actor_aid: string;
  actor_name: string;
  created_at: string;
}

const SEV_COLOR: Record<string, string> = {
  CRITICAL: "red",
  STANDARD: "yellow",
  SILENT: "gray",
  GOVERNANCE: "violet",
};

const EVENT_LABEL: Record<string, string> = {
  CREATED: "Created",
  UPDATED: "Updated",
  DEPRECATED: "Deprecated",
  OWNERS_REASSIGNED: "Owners Reassigned",
  DELETED: "Deleted",
};

function SeverityBadge({ sev }: { sev: string | null }) {
  if (!sev) return null;
  return <Badge color={SEV_COLOR[sev] ?? "gray"} size="sm">{sev}</Badge>;
}

function VersionArrow({ from, to }: { from?: string | null; to?: string | null }) {
  if (!from && !to) return null;
  if (!from) return <Text size="xs">{to}</Text>;
  if (from === to) return <Text size="xs">{to}</Text>;
  return (
    <Text size="xs" c="dimmed">
      {from} → {to}
    </Text>
  );
}

function DiffItemRow({ item }: { item: DiffItem }) {
  const color = { CRITICAL: "red", STANDARD: "yellow", SILENT: "gray" }[item.severity] ?? "gray";
  return (
    <Group gap="xs" align="flex-start">
      <Badge size="xs" color={color} variant="light" miw={80}>{item.severity}</Badge>
      <Box style={{ flex: 1 }}>
        <Text size="xs">{item.message}</Text>
        <Text size="xs" c="dimmed" ff="monospace">{item.location}</Text>
        {(item.before || item.after) && (
          <Text size="xs" c="dimmed">
            {item.before && <><Text span c="red">{item.before}</Text> → </>}
            {item.after && <Text span c="green">{item.after}</Text>}
          </Text>
        )}
      </Box>
    </Group>
  );
}

export function ChangelogTab({ apiId }: { apiId: string }) {
  const { data, isLoading, error } = useChangelog(apiId);
  const [openEntry, setOpenEntry] = useState<string | null>(null);

  if (isLoading) return <Loader size="sm" />;
  if (error) return <Alert color="red">Failed to load changelog</Alert>;
  if (!data || data.length === 0) return <Text c="dimmed">No changelog entries</Text>;

  return (
    <Stack gap="xs">
      {(data as ChangelogEntry[]).map((entry) => (
        <Box key={entry.id} style={{ border: "1px solid var(--mantine-color-gray-2)", borderRadius: 8 }}>
          {/* Header row — always visible */}
          <Group
            px="md"
            py="sm"
            justify="space-between"
            style={{ cursor: "pointer" }}
            onClick={() => setOpenEntry(openEntry === entry.id ? null : entry.id)}
          >
            <Group gap="sm">
              <Text size="xs" c="dimmed">{new Date(entry.created_at).toLocaleString()}</Text>
              <Badge size="xs" variant="outline" color="gray">rev {entry.revision}</Badge>
              <Badge size="xs" variant="light" color="blue">{EVENT_LABEL[entry.event_type] ?? entry.event_type}</Badge>
              <VersionArrow from={entry.version_from} to={entry.version_to} />
              {entry.severity && <SeverityBadge sev={entry.severity} />}
              {entry.severity_overridden && entry.detected_severity && (
                <Text size="xs" c="dimmed">
                  (detected: {entry.detected_severity})
                </Text>
              )}
            </Group>
            <Group gap="xs">
              <Text size="xs" c="dimmed">by {entry.actor_name}</Text>
              <Text size="xs" c="dimmed">{openEntry === entry.id ? "▲" : "▼"}</Text>
            </Group>
          </Group>

          {/* Expandable detail */}
          <Collapse in={openEntry === entry.id}>
            <Divider />
            <Stack px="md" py="sm" gap="sm">
              {/* Change note */}
              {entry.change_note && (
                <Box>
                  <Text size="xs" fw={600} c="dimmed" mb={2}>Note</Text>
                  <Text size="sm">{entry.change_note}</Text>
                </Box>
              )}

              {/* Suppression reason */}
              {entry.suppression_reason && (
                <Alert color="orange" icon={<IconAlertTriangle size={14} />} p="xs">
                  <Text size="xs" fw={600}>Alert suppressed</Text>
                  <Text size="xs">{entry.suppression_reason}</Text>
                </Alert>
              )}

              {/* Alert status */}
              {entry.event_type !== "CREATED" && (
                <Group gap="xs">
                  <ThemeIcon size="xs" color={entry.alert_sent ? "green" : "gray"} variant="light">
                    {entry.alert_sent ? <IconCheck size={10} /> : <IconClock size={10} />}
                  </ThemeIcon>
                  <Text size="xs" c="dimmed">
                    {entry.alert_sent
                      ? `Alert sent to ${entry.recipient_count} recipient(s)`
                      : "No alert sent"}
                  </Text>
                </Group>
              )}

              {/* Diff items */}
              {entry.diff_items && entry.diff_items.length > 0 && (
                <Box>
                  <Text size="xs" fw={600} c="dimmed" mb={4}>Changes</Text>
                  <Stack gap={4}>
                    {entry.diff_items.map((item, idx) => (
                      <DiffItemRow key={idx} item={item} />
                    ))}
                  </Stack>
                </Box>
              )}
            </Stack>
          </Collapse>
        </Box>
      ))}
    </Stack>
  );
}
