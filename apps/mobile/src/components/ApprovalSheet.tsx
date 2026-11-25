import type { ApprovalRequestedPayload, Locale } from "@agent/contracts";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { formatDateTime } from "@/lib/format";

export interface ApprovalSheetProps {
  readonly approval: ApprovalRequestedPayload | null;
  readonly locale?: Locale;
  readonly submitting?: boolean;
  readonly onResolve: (approvalId: string, approved: boolean) => Promise<void> | void;
}

export function ApprovalSheet({
  approval,
  locale = "th",
  submitting = false,
  onResolve,
}: ApprovalSheetProps) {
  if (!approval) return null;

  const isHighRisk = approval.risk === "high";
  const title = locale === "th" ? "คำขออนุมัติการทำงาน" : "Action Approval Required";
  const approveLabel = locale === "th" ? "อนุมัติ" : "Approve";
  const rejectLabel = locale === "th" ? "ปฏิเสธ" : "Reject";

  return (
    <View testID="approval-sheet" style={styles.sheet}>
      <View style={styles.header}>
        <Text style={styles.title}>{title}</Text>
        <Text style={[styles.riskBadge, isHighRisk ? styles.riskHigh : styles.riskNormal]}>
          {approval.risk.toUpperCase()}
        </Text>
      </View>

      <Text style={styles.action}>{approval.action}</Text>
      <Text style={styles.expiry}>
        {locale === "th" ? "หมดอายุ: " : "Expires: "}
        {formatDateTime(approval.expires_at, locale)}
      </Text>

      <View style={styles.actions}>
        <Pressable
          testID="approval-reject"
          accessibilityRole="button"
          disabled={submitting}
          onPress={() => void onResolve(approval.approval_id, false)}
          style={[styles.button, styles.rejectButton]}
        >
          <Text style={styles.rejectText}>{rejectLabel}</Text>
        </Pressable>

        <Pressable
          testID="approval-approve"
          accessibilityRole="button"
          disabled={submitting}
          onPress={() => void onResolve(approval.approval_id, true)}
          style={[styles.button, styles.approveButton]}
        >
          <Text style={styles.approveText}>{approveLabel}</Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  sheet: {
    backgroundColor: "#FFFFFF",
    borderTopLeftRadius: 18,
    borderTopRightRadius: 18,
    padding: 16,
    borderWidth: 1,
    borderColor: "#E2E8F0",
    gap: 10,
  },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  title: {
    fontSize: 16,
    fontWeight: "700",
    color: "#0F172A",
  },
  riskBadge: {
    fontSize: 11,
    fontWeight: "700",
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
  },
  riskHigh: {
    backgroundColor: "#FEE2E2",
    color: "#B91C1C",
  },
  riskNormal: {
    backgroundColor: "#FEF3C7",
    color: "#B45309",
  },
  action: {
    fontSize: 14,
    color: "#1E293B",
  },
  expiry: {
    fontSize: 12,
    color: "#64748B",
  },
  actions: {
    flexDirection: "row",
    gap: 10,
    marginTop: 4,
  },
  button: {
    flex: 1,
    paddingVertical: 12,
    borderRadius: 10,
    alignItems: "center",
  },
  rejectButton: {
    backgroundColor: "#F1F5F9",
  },
  approveButton: {
    backgroundColor: "#15803D",
  },
  rejectText: {
    color: "#334155",
    fontWeight: "600",
  },
  approveText: {
    color: "#FFFFFF",
    fontWeight: "600",
  },
});
