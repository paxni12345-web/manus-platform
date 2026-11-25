import type { FileRef } from "@agent/contracts";
import * as Linking from "expo-linking";
import { Stack, useLocalSearchParams } from "expo-router";
import * as Sharing from "expo-sharing";
import { useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text, View } from "react-native";

import { ApprovalSheet } from "@/components/ApprovalSheet";
import { AskUserSheet } from "@/components/AskUserSheet";
import { BrowserFrameView } from "@/components/BrowserFrameView";
import { Composer } from "@/components/Composer";
import { ErrorBanner } from "@/components/ErrorBanner";
import { FileRow } from "@/components/FileRow";
import { MessageBubble } from "@/components/MessageBubble";
import { PlanChecklist } from "@/components/PlanChecklist";
import { TaskStatusPill } from "@/components/TaskStatusPill";
import { ToolCallRow } from "@/components/ToolCallRow";
import { useAuth } from "@/hooks/use-auth";
import { useOfflineQueue } from "@/hooks/use-offline-queue";
import { useTaskStream } from "@/hooks/use-task-stream";
import { useTaskDetail } from "@/hooks/use-tasks";
import { apiClient } from "@/lib/api-client";

export default function TaskDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { locale } = useAuth();
  const taskQuery = useTaskDetail(id);
  const { state, connectionStatus, error, reconnect } = useTaskStream({ taskId: id });
  const isOnline = connectionStatus !== "error";
  const { enqueueOrSend, pending } = useOfflineQueue({ isOnline });
  const [submitting, setSubmitting] = useState(false);

  const handleOpenFile = async (file: FileRef) => {
    const signed = await apiClient.getFileSignedUrl(file.id);
    await Linking.openURL(signed.url);
  };

  const handleShareFile = async (file: FileRef) => {
    const signed = await apiClient.getFileSignedUrl(file.id);
    if (await Sharing.isAvailableAsync()) {
      await Sharing.shareAsync(signed.url);
    } else {
      await Linking.openURL(signed.url);
    }
  };

  const handleApproval = async (approvalId: string, approved: boolean) => {
    if (!id) return;
    setSubmitting(true);
    try {
      await apiClient.postTaskMessage(id, { approval_id: approvalId, approved });
    } finally {
      setSubmitting(false);
    }
  };

  const handleAskUser = async (answer: string) => {
    if (!id) return;
    setSubmitting(true);
    try {
      await enqueueOrSend({ taskId: id, content: answer });
    } finally {
      setSubmitting(false);
    }
  };

  const status = state.events.length > 0 ? state.status : (taskQuery.data?.status ?? state.status);

  return (
    <KeyboardAvoidingView
      style={styles.root}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <Stack.Screen
        options={{
          title: taskQuery.data?.title ?? (locale === "th" ? "รายละเอียดงาน" : "Task"),
        }}
      />

      <View style={styles.statusBar}>
        <TaskStatusPill status={status} locale={locale} />
        {pending.length > 0 ? (
          <Text style={styles.queuedText}>
            {locale === "th" ? `รอส่ง ${pending.length}` : `${pending.length} queued`}
          </Text>
        ) : null}
      </View>

      <ErrorBanner message={error} locale={locale} onRetry={reconnect} />

      <ScrollView testID="task-stream-list" contentContainerStyle={styles.scroll}>
        <PlanChecklist plan={state.plan} locale={locale} />
        <BrowserFrameView frame={state.latestBrowserFrame} locale={locale} />

        {state.messages.map((msg) => (
          <MessageBubble
            key={msg.id}
            role={msg.role}
            content={msg.content}
            streaming={msg.streaming}
          />
        ))}

        {state.toolCalls.map((call) => (
          <ToolCallRow key={call.stepId} entry={call} locale={locale} />
        ))}

        {state.files.length > 0 ? (
          <View style={styles.filesSection}>
            <Text style={styles.sectionTitle}>{locale === "th" ? "ไฟล์" : "Files"}</Text>
            {state.files.map((file) => (
              <FileRow
                key={file.id}
                file={file}
                locale={locale}
                onOpen={(f) => void handleOpenFile(f)}
                onShare={(f) => void handleShareFile(f)}
              />
            ))}
          </View>
        ) : null}
      </ScrollView>

      <ApprovalSheet
        approval={state.pendingApproval}
        locale={locale}
        submitting={submitting}
        onResolve={handleApproval}
      />

      <AskUserSheet
        askUser={state.pendingAskUser}
        locale={locale}
        submitting={submitting}
        onSubmit={handleAskUser}
      />

      <Composer
        locale={locale}
        onSend={async (content) => {
          if (!id) return;
          await enqueueOrSend({ taskId: id, content });
        }}
      />
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#F8FAFC" },
  statusBar: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 10,
    backgroundColor: "#FFFFFF",
    borderBottomWidth: 1,
    borderBottomColor: "#E2E8F0",
  },
  queuedText: { fontSize: 12, color: "#B45309", fontWeight: "600" },
  scroll: { padding: 14, gap: 10, paddingBottom: 28 },
  filesSection: { gap: 8, marginTop: 8 },
  sectionTitle: { fontSize: 13, fontWeight: "700", color: "#334155" },
});
