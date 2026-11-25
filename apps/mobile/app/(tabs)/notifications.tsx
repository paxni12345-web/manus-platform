import { useRouter } from "expo-router";
import { FlatList, Pressable, StyleSheet, Text, View } from "react-native";

import { EmptyState } from "@/components/EmptyState";
import { useAuth } from "@/hooks/use-auth";
import { usePush } from "@/hooks/use-push";
import { parsePushNotificationData } from "@/lib/deep-links";
import { formatRelativeTime } from "@/lib/format";

export default function NotificationsScreen() {
  const router = useRouter();
  const { locale } = useAuth();
  const { notifications, permissionGranted, registering, register } = usePush(false);

  return (
    <View testID="notifications-screen" style={styles.container}>
      {!permissionGranted ? (
        <View style={styles.promptCard}>
          <Text style={styles.promptText}>
            {locale === "th"
              ? "เปิดการแจ้งเตือนเพื่อรับคำขออนุมัติและสถานะงานแบบทันที"
              : "Enable push notifications for instant task updates and approvals"}
          </Text>
          <Pressable
            accessibilityRole="button"
            disabled={registering}
            onPress={() => void register()}
            style={styles.enableBtn}
          >
            <Text style={styles.enableText}>
              {locale === "th" ? "เปิดการแจ้งเตือน" : "Enable Notifications"}
            </Text>
          </Pressable>
        </View>
      ) : null}

      <FlatList
        data={notifications}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        renderItem={({ item }) => (
          <Pressable
            style={styles.card}
            onPress={() => {
              const target = parsePushNotificationData(item.data);
              if (!target) return;
              if (target.route === "/task/[id]") {
                router.push({ pathname: "/task/[id]", params: { id: target.params.id } });
              } else if (target.route === "/approval/[id]") {
                router.push({
                  pathname: "/approval/[id]",
                  params: {
                    id: target.params.id,
                    ...(target.params.taskId ? { taskId: target.params.taskId } : {}),
                  },
                });
              }
            }}
          >
            <Text style={styles.title}>{item.title}</Text>
            <Text style={styles.body}>{item.body}</Text>
            <Text style={styles.time}>{formatRelativeTime(item.receivedAt, locale)}</Text>
          </Pressable>
        )}
        ListEmptyComponent={
          <EmptyState
            title={locale === "th" ? "ยังไม่มีการแจ้งเตือน" : "No notifications yet"}
          />
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#F8FAFC", padding: 16, gap: 12 },
  promptCard: {
    backgroundColor: "#EFF6FF",
    borderRadius: 12,
    padding: 14,
    gap: 10,
    borderWidth: 1,
    borderColor: "#BFDBFE",
  },
  promptText: { fontSize: 13, color: "#1E3A8A" },
  enableBtn: {
    backgroundColor: "#1D4ED8",
    borderRadius: 8,
    paddingVertical: 10,
    alignItems: "center",
  },
  enableText: { color: "#FFFFFF", fontWeight: "600", fontSize: 13 },
  list: { gap: 10, paddingBottom: 24 },
  card: {
    backgroundColor: "#FFFFFF",
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: "#E2E8F0",
    gap: 4,
  },
  title: { fontSize: 14, fontWeight: "700", color: "#0F172A" },
  body: { fontSize: 13, color: "#334155" },
  time: { fontSize: 11, color: "#64748B" },
});
