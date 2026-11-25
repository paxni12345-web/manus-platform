import { Stack, useLocalSearchParams, useRouter } from "expo-router";
import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";

import { ApprovalSheet } from "@/components/ApprovalSheet";
import { ErrorBanner } from "@/components/ErrorBanner";
import { useAuth } from "@/hooks/use-auth";
import { apiClient } from "@/lib/api-client";

export default function ApprovalDeepLinkScreen() {
  const router = useRouter();
  const { id, taskId } = useLocalSearchParams<{ id: string; taskId?: string }>();
  const { locale } = useAuth();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleResolve = async (approvalId: string, approved: boolean) => {
    if (!taskId) {
      setError(locale === "th" ? "ไม่พบรหัสงานสำหรับคำขออนุมัตินี้" : "Missing taskId for approval");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await apiClient.postTaskMessage(taskId, { approval_id: approvalId, approved });
      router.replace({ pathname: "/task/[id]", params: { id: taskId } });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit approval");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <View testID="approval-screen" style={styles.container}>
      <Stack.Screen options={{ title: locale === "th" ? "อนุมัติคำขอ" : "Approval Request" }} />
      <ErrorBanner message={error} locale={locale} />
      <Text style={styles.info}>
        {locale === "th" ? `รหัสคำขอ: ${id ?? "-"}` : `Approval ID: ${id ?? "-"}`}
      </Text>
      {id ? (
        <ApprovalSheet
          approval={{
            approval_id: id,
            action: locale === "th" ? "ยืนยันการดำเนินการตามคำขอจากแจ้งเตือน" : "Confirm action from notification",
            risk: "medium",
            expires_at: new Date(Date.now() + 15 * 60_000).toISOString(),
          }}
          locale={locale}
          submitting={submitting}
          onResolve={handleResolve}
        />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#F8FAFC", padding: 16, gap: 16, justifyContent: "center" },
  info: { fontSize: 13, color: "#475569", textAlign: "center" },
});
