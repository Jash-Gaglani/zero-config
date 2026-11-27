import {
  ActionIcon, Badge, Box, Button, Divider, Drawer, Group, Indicator,
  ScrollArea, Stack, Text, ThemeIcon, Tooltip,
} from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { notifications as mantineNotif } from "@mantine/notifications";
import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { IconBell, IconCheck, IconAlertTriangle, IconX } from "@tabler/icons-react";
import { useMarkAllRead, useMarkRead, useNotifications } from "../../api/hooks/governance";

interface NotifItem {
  id: string;
  api_id: string | null;
  api_name: string;
  api_path: string;
  api_deleted: boolean;
  event_type: string;
  severity: string;
  high_priority: boolean;
  version_from: string | null;
  version_to: string | null;
  actor_aid: string;
  note: string;
  diff_summary: string;
  changelog_id: string | null;
  is_read: boolean;
  created_at: string;
}

const SEV_COLOR: Record<string, string> = {
  CRITICAL: "red",
  STANDARD: "yellow",
  SILENT: "gray",
  GOVERNANCE: "violet",
};

function timeAgo(iso: string) {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs} hr ago`;
  return `${Math.floor(hrs / 24)} days ago`;
}

export function NotificationBell() {
  const [opened, { open, close }] = useDisclosure(false);
  const { data } = useNotifications();
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();
  const navigate = useNavigate();

  const prevUnreadRef = useRef<number>(0);

  // Toast when a new CRITICAL arrives during polling
  useEffect(() => {
    if (!data) return;
    const currentUnread: number = data.unread_count ?? 0;
    const prev = prevUnreadRef.current;
    if (currentUnread > prev && prev > 0) {
      const newItems: NotifItem[] = (data.items ?? []).filter((n: NotifItem) => !n.is_read && n.high_priority);
      if (newItems.length > 0) {
        mantineNotif.show({
          color: "red",
          title: "Critical Alert",
          message: `${newItems[0].api_name}: ${newItems[0].note}`,
          autoClose: 8000,
        });
      }
    }
    prevUnreadRef.current = currentUnread;
  }, [data]);

  const unreadCount: number = data?.unread_count ?? 0;
  const hasHighPriority = (data?.items ?? []).some((n: NotifItem) => !n.is_read && n.high_priority);
  const items: NotifItem[] = data?.items ?? [];

  async function handleClick(item: NotifItem) {
    try {
      await markRead.mutateAsync(item.id);
    } catch { /* ignore */ }
    if (item.api_deleted || !item.api_id) {
      // Navigate to tombstone (api page will show tombstone)
      if (item.api_id) navigate(`/apis/${item.api_id}`);
    } else if (item.api_id) {
      navigate(`/apis/${item.api_id}?tab=changelog`);
    }
    close();
  }

  async function handleMarkAll() {
    try {
      await markAll.mutateAsync();
    } catch { /* ignore */ }
  }

  return (
    <>
      <Indicator
        inline
        label={unreadCount > 0 ? String(unreadCount > 99 ? "99+" : unreadCount) : undefined}
        color={hasHighPriority ? "red" : "blue"}
        size={16}
        disabled={unreadCount === 0}
        processing={hasHighPriority}
      >
        <ActionIcon variant="subtle" size="lg" onClick={open} aria-label="Notifications">
          <IconBell size={20} />
        </ActionIcon>
      </Indicator>

      <Drawer
        opened={opened}
        onClose={close}
        title={
          <Group justify="space-between" style={{ width: "100%" }}>
            <Text fw={600}>Notifications</Text>
            {unreadCount > 0 && (
              <Button size="xs" variant="subtle" onClick={handleMarkAll} loading={markAll.isPending}>
                Mark all read
              </Button>
            )}
          </Group>
        }
        position="right"
        size="md"
      >
        <ScrollArea h="calc(100vh - 80px)">
          {items.length === 0 ? (
            <Stack align="center" mt="xl" gap="xs">
              <ThemeIcon size="xl" color="gray" variant="light">
                <IconCheck size={24} />
              </ThemeIcon>
              <Text c="dimmed">You&apos;re all caught up</Text>
            </Stack>
          ) : (
            <Stack gap={0}>
              {items.map((item) => (
                <Box key={item.id}>
                  <Box
                    px="md"
                    py="sm"
                    onClick={() => handleClick(item)}
                    style={{
                      cursor: "pointer",
                      background: item.is_read ? undefined : "var(--mantine-color-blue-0)",
                      opacity: item.is_read ? 0.7 : 1,
                    }}
                  >
                    <Group justify="space-between" wrap="nowrap">
                      <Group gap="xs" wrap="nowrap" style={{ flex: 1, minWidth: 0 }}>
                        <Badge size="sm" color={SEV_COLOR[item.severity] ?? "gray"} variant="filled" miw={70}>
                          {item.severity}
                        </Badge>
                        <Box style={{ flex: 1, minWidth: 0 }}>
                          <Text size="sm" fw={item.is_read ? 400 : 600} truncate>
                            {item.api_name}
                            {item.api_deleted ? " (deleted)" : ""}
                          </Text>
                          <Text size="xs" c="dimmed" truncate>{item.api_path}</Text>
                        </Box>
                      </Group>
                      <Text size="xs" c="dimmed" style={{ whiteSpace: "nowrap" }}>
                        {timeAgo(item.created_at)}
                      </Text>
                    </Group>

                    {/* Version arrow */}
                    {item.version_from && item.version_to && item.version_from !== item.version_to && (
                      <Text size="xs" c="dimmed" mt={2}>
                        {item.version_from} → {item.version_to}
                      </Text>
                    )}
                    {item.event_type === "DELETED" && (
                      <Text size="xs" c="red" mt={2}>DELETED</Text>
                    )}

                    {/* Note */}
                    {item.note && (
                      <Text size="xs" c="dimmed" mt={2} lineClamp={2}>{item.note}</Text>
                    )}

                    {/* Diff summary preview */}
                    {item.diff_summary && (
                      <Text size="xs" c="dimmed" mt={2} lineClamp={1} ff="monospace">
                        {item.diff_summary.split("\n")[0]}
                      </Text>
                    )}

                    <Text size="xs" c="dimmed" mt={2}>by {item.actor_aid}</Text>
                  </Box>
                  <Divider />
                </Box>
              ))}
            </Stack>
          )}
        </ScrollArea>
      </Drawer>
    </>
  );
}
