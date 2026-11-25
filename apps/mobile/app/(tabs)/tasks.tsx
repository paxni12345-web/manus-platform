import { useRouter } from "expo-router";
import { FlatList, RefreshControl, StyleSheet, View } from "react-native";

import { EmptyState } from "@/components/EmptyState";
import { ErrorBanner } from "@/components/ErrorBanner";
import { TaskCard } from "@/components/TaskCard";
import { useAuth } from "@/hooks/use-auth";
import { useTasks } from "@/hooks/use-tasks";

export default function TasksScreen() {
  const router = useRouter();
  const { locale } = useAuth();
  const { data, isLoading, error, refetch } = useTasks(50);

  return (
    <View testID="tasks-screen" style={styles.container}>
      <ErrorBanner
        message={error instanceof Error ? error.message : null}
        locale={locale}
        onRetry={() => void refetch()}
      />

      <FlatList
        data={data?.items ?? []}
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
              title={locale === "th" ? "ไม่พบประวัติงาน" : "No task history"}
              actionLabel={locale === "th" ? "สร้างงานใหม่" : "New Task"}
              onAction={() => router.push("/new")}
            />
          ) : null
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#F8FAFC", padding: 16, gap: 10 },
  list: { gap: 10, paddingBottom: 24 },
});
