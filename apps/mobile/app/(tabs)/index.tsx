import { useRouter } from "expo-router";
import { FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from "react-native";

import { EmptyState } from "@/components/EmptyState";
import { ErrorBanner } from "@/components/ErrorBanner";
import { TaskCard } from "@/components/TaskCard";
import { useAuth } from "@/hooks/use-auth";
import { useTasks } from "@/hooks/use-tasks";

export default function HomeScreen() {
  const router = useRouter();
  const { user, locale } = useAuth();
  const { data, isLoading, error, refetch } = useTasks(8);

  const tasks = data?.items ?? [];

  return (
    <View testID="home-screen" style={styles.container}>
      <View style={styles.banner}>
        <Text style={styles.greeting}>
          {locale === "th" ? `สวัสดี ${user?.name ?? ""}` : `Hello ${user?.name ?? ""}`}
        </Text>
        <Pressable
          testID="start-new-task-btn"
          accessibilityRole="button"
          onPress={() => router.push("/new")}
          style={styles.newTaskBtn}
        >
          <Text style={styles.newTaskText}>
            {locale === "th" ? "+ เริ่มงานใหม่" : "+ New Task"}
          </Text>
        </Pressable>
      </View>

      <ErrorBanner
        message={error instanceof Error ? error.message : null}
        locale={locale}
        onRetry={() => void refetch()}
      />

      <Text style={styles.sectionTitle}>
        {locale === "th" ? "งานล่าสุด" : "Recent Tasks"}
      </Text>

      <FlatList
        data={tasks}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        refreshControl={
          <RefreshControl refreshing={isLoading} onRefresh={() => void refetch()} />
        }
        renderItem={({ item }) => (
          <TaskCard
            task={item}
            locale={locale}
            onPress={(id) => router.push({ pathname: "/task/[id]", params: { id } })}
          />
        )}
        ListEmptyComponent={
          !isLoading ? (
            <EmptyState
              title={locale === "th" ? "ยังไม่มีงานล่าสุด" : "No recent tasks"}
              description={
                locale === "th"
                  ? "เริ่มต้นสั่งงานแรกของคุณได้เลย"
                  : "Start your first autonomous task"
              }
              actionLabel={locale === "th" ? "สร้างงาน" : "Create Task"}
              onAction={() => router.push("/new")}
            />
          ) : null
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#F8FAFC", padding: 16, gap: 12 },
  banner: {
    backgroundColor: "#1D4ED8",
    borderRadius: 16,
    padding: 16,
    gap: 12,
  },
  greeting: { color: "#FFFFFF", fontSize: 18, fontWeight: "700" },
  newTaskBtn: {
    backgroundColor: "#FFFFFF",
    borderRadius: 10,
    paddingVertical: 10,
    alignItems: "center",
  },
  newTaskText: { color: "#1D4ED8", fontSize: 14, fontWeight: "700" },
  sectionTitle: { fontSize: 15, fontWeight: "700", color: "#0F172A" },
  list: { gap: 10, paddingBottom: 24 },
});
