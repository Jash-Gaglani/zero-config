import { Button } from "@mantine/core";
import { IconEye, IconEyeOff } from "@tabler/icons-react";
import { notifications } from "@mantine/notifications";
import { useWatch } from "../../api/hooks/governance";

interface Props {
  apiId: string;
  isWatching: boolean;
  watcherCount: number;
  disabled?: boolean;
}

export function WatchButton({ apiId, isWatching, watcherCount, disabled }: Props) {
  const watchMutation = useWatch(apiId);

  async function toggle() {
    try {
      await watchMutation.mutateAsync(!isWatching);
    } catch {
      notifications.show({ color: "red", message: "Failed to update watch" });
    }
  }

  return (
    <Button
      size="xs"
      variant={isWatching ? "filled" : "outline"}
      color={isWatching ? "blue" : "gray"}
      leftSection={isWatching ? <IconEyeOff size={14} /> : <IconEye size={14} />}
      onClick={toggle}
      loading={watchMutation.isPending}
      disabled={disabled}
    >
      {isWatching ? "Watching" : "Watch"} · {watcherCount}
    </Button>
  );
}
