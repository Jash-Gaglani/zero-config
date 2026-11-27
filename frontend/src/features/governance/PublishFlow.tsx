import {
  Alert, Badge, Box, Button, Collapse, Divider, Group, Loader, Modal,
  Select, Stack, Text, Textarea, TextInput, Title,
} from "@mantine/core";
import { useEffect, useState } from "react";
import { notifications } from "@mantine/notifications";
import { IconAlertTriangle, IconCheck } from "@tabler/icons-react";
import { useUpdateCommit, useUpdatePreview } from "../../api/hooks/governance";

interface DiffItem {
  severity: "CRITICAL" | "STANDARD" | "SILENT";
  kind: string;
  location: string;
  message: string;
  before?: string | null;
  after?: string | null;
}

interface DiffVerdict {
  has_changes: boolean;
  detected_severity: "CRITICAL" | "STANDARD" | "SILENT";
  items: DiffItem[];
  diff_summary: string;
  default_notify: boolean;
  version_from: string;
  version_to: string;
  suggested_version: string | null;
  version_warning: string | null;
  watcher_count: number;
  recipients_preview: string[];
  base_revision: number;
}

interface UpdateCommitResult {
  api: unknown;
  changelog_entry: unknown;
  notified_count: number;
}

interface Props {
  apiId: string;
  baseRevision: number;
  document: unknown;
  opened: boolean;
  onClose: () => void;
  onPublished: (r: UpdateCommitResult) => void;
}

const SEV_COLOR: Record<string, string> = { CRITICAL: "red", STANDARD: "yellow", SILENT: "gray" };

export function PublishFlow({ apiId, baseRevision, document, opened, onClose, onPublished }: Props) {
  const previewMutation = useUpdatePreview(apiId);
  const commitMutation = useUpdateCommit(apiId);

  const [verdict, setVerdict] = useState<DiffVerdict | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const [version, setVersion] = useState("");
  const [notifyWatchers, setNotifyWatchers] = useState(true);
  const [severityOverride, setSeverityOverride] = useState<string | null>(null);
  const [changeNote, setChangeNote] = useState("");
  const [suppressionReason, setSuppressionReason] = useState("");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  // Run preview on open
  useEffect(() => {
    if (!opened) return;
    setVerdict(null);
    setPreviewError(null);
    setFieldErrors({});
    previewMutation.mutate(
      { base_revision: baseRevision, document },
      {
        onSuccess: (data: DiffVerdict) => {
          setVerdict(data);
          setVersion((document as any)?.version ?? "");
          setNotifyWatchers(data.default_notify);
          setSeverityOverride(null);
          setChangeNote("");
          setSuppressionReason("");
        },
        onError: (err: any) => {
          const code = err?.apiError?.code;
          if (code === "STALE_REVISION") {
            setPreviewError("stale");
          } else {
            setPreviewError(err?.message ?? "Preview failed");
          }
        },
      }
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [opened]);

  const detectedSev = verdict?.detected_severity ?? "SILENT";
  const showGuardrail = detectedSev === "CRITICAL" && !notifyWatchers;
  const suppressionOk = suppressionReason.trim().length >= 10;

  const canPublish =
    verdict?.has_changes &&
    changeNote.trim().length >= 3 &&
    (!showGuardrail || suppressionOk);

  async function handlePublish() {
    if (!verdict) return;
    setFieldErrors({});
    try {
      const result = await commitMutation.mutateAsync({
        base_revision: baseRevision,
        document: { ...(document as any), version },
        verification: {
          notify_watchers: notifyWatchers,
          severity_override: severityOverride || null,
          change_note: changeNote,
          suppression_reason: showGuardrail ? suppressionReason : null,
        },
      });
      notifications.show({ color: "green", message: `Published! ${result.notified_count} notified.` });
      onPublished(result);
    } catch (err: any) {
      const code = err?.apiError?.code;
      if (code === "STALE_REVISION") {
        setPreviewError("stale");
      } else if (code === "VALIDATION") {
        const issues: { path: string; message: string }[] = err?.apiError?.details?.issues ?? [];
        const errs: Record<string, string> = {};
        for (const issue of issues) errs[issue.path] = issue.message;
        setFieldErrors(errs);
      } else {
        notifications.show({ color: "red", message: err?.message ?? "Publish failed" });
      }
    }
  }

  // Severity override options (GOVERNANCE not allowed)
  const sevOptions = [
    { value: "", label: "Keep detected" },
    { value: "CRITICAL", label: "Critical" },
    { value: "STANDARD", label: "Standard" },
    { value: "SILENT", label: "Silent" },
  ];

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      title={<Title order={4}>Publish Changes</Title>}
      size="lg"
      closeOnClickOutside={false}
    >
      {/* Loading preview */}
      {previewMutation.isPending && !verdict && (
        <Stack align="center" py="xl">
          <Loader size="sm" />
          <Text size="sm" c="dimmed">Analyzing changes…</Text>
        </Stack>
      )}

      {/* Stale error */}
      {previewError === "stale" && (
        <Alert color="orange" icon={<IconAlertTriangle size={16} />} mb="md">
          <Text fw={600}>Someone else published changes.</Text>
          <Text size="sm">Please reload the editor to get the latest version.</Text>
          <Button size="xs" mt="xs" onClick={onClose}>Close</Button>
        </Alert>
      )}

      {/* Other error */}
      {previewError && previewError !== "stale" && (
        <Alert color="red" mb="md">{previewError}</Alert>
      )}

      {/* No changes */}
      {verdict && !verdict.has_changes && (
        <Alert color="blue" icon={<IconCheck size={16} />}>
          No changes detected between the current and submitted document.
        </Alert>
      )}

      {/* Verdict panel */}
      {verdict && verdict.has_changes && (
        <Stack gap="md">
          {/* Header: severity + watcher count */}
          <Group>
            <Badge size="lg" color={SEV_COLOR[detectedSev]} variant="filled">
              {detectedSev}
            </Badge>
            <Text size="sm" c="dimmed">
              {verdict.watcher_count} watcher(s) · {verdict.recipients_preview.length} would be notified
            </Text>
          </Group>

          {/* Version warning */}
          {verdict.version_warning && (
            <Alert color="orange" icon={<IconAlertTriangle size={14} />} p="xs">
              <Group justify="space-between">
                <Text size="xs">{verdict.version_warning}</Text>
                {verdict.suggested_version && (
                  <Button size="xs" variant="outline" onClick={() => setVersion(verdict.suggested_version!)}>
                    Apply {verdict.suggested_version}
                  </Button>
                )}
              </Group>
            </Alert>
          )}

          {/* Diff items list */}
          <Box>
            <Text size="sm" fw={600} mb={6}>Changes</Text>
            <Stack gap={4}>
              {verdict.items.map((item, i) => (
                <Group key={i} gap="xs" align="flex-start">
                  <Badge size="xs" color={SEV_COLOR[item.severity]} variant="light" miw={70}>
                    {item.severity}
                  </Badge>
                  <Box style={{ flex: 1 }}>
                    <Text size="xs">{item.message}</Text>
                    <Text size="xs" c="dimmed" ff="monospace">{item.location}</Text>
                    {(item.before || item.after) && (
                      <Text size="xs" c="dimmed">
                        {item.before && <Text span c="red">{item.before}</Text>}
                        {item.before && item.after && " → "}
                        {item.after && <Text span c="green">{item.after}</Text>}
                      </Text>
                    )}
                  </Box>
                </Group>
              ))}
            </Stack>
          </Box>

          <Divider />

          {/* Controls */}
          <Stack gap="sm">
            {/* Version */}
            <TextInput
              label="Version"
              value={version}
              onChange={(e) => setVersion(e.currentTarget.value)}
              error={fieldErrors["document.version"]}
              size="sm"
            />

            {/* Notify toggle */}
            <Group>
              <Text size="sm" fw={500}>Notify watchers</Text>
              <Button
                size="xs"
                variant={notifyWatchers ? "filled" : "outline"}
                color={notifyWatchers ? "blue" : "gray"}
                onClick={() => setNotifyWatchers(!notifyWatchers)}
              >
                {notifyWatchers ? "ON" : "OFF"}
              </Button>
            </Group>

            {/* Guardrail: CRITICAL + notify OFF */}
            <Collapse in={showGuardrail}>
              <Alert color="orange" icon={<IconAlertTriangle size={14} />} p="xs">
                <Text size="xs" fw={600}>Suppression required</Text>
                <Text size="xs">Turning off notifications for a Critical change requires a reason (10+ chars).</Text>
              </Alert>
              <Textarea
                mt="xs"
                label="Suppression Reason"
                placeholder="Coordinated with consumers in advance"
                value={suppressionReason}
                onChange={(e) => setSuppressionReason(e.currentTarget.value)}
                error={fieldErrors["verification.suppression_reason"] || (showGuardrail && suppressionReason.length > 0 && !suppressionOk ? "Must be at least 10 characters" : undefined)}
                minRows={2}
                size="sm"
              />
            </Collapse>

            {/* Severity override */}
            <Select
              label="Severity override"
              description="Override the detected severity (optional)"
              value={severityOverride ?? ""}
              onChange={(v) => setSeverityOverride(v || null)}
              data={sevOptions}
              size="sm"
            />

            {/* Change note */}
            <Textarea
              label="Change Note"
              description="Required · 3-200 characters"
              placeholder="Describe what changed and why"
              value={changeNote}
              onChange={(e) => setChangeNote(e.currentTarget.value)}
              error={fieldErrors["verification.change_note"]}
              maxLength={200}
              minRows={2}
              size="sm"
              rightSection={
                <Text size="xs" c="dimmed">{changeNote.length}/200</Text>
              }
            />
          </Stack>

          {/* Actions */}
          <Group justify="flex-end" mt="sm">
            <Button variant="default" onClick={onClose}>Cancel</Button>
            <Button
              onClick={handlePublish}
              loading={commitMutation.isPending}
              disabled={!canPublish}
              color="blue"
            >
              Publish
            </Button>
          </Group>
        </Stack>
      )}
    </Modal>
  );
}
