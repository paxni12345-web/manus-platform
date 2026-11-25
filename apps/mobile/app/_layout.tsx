import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import * as Linking from "expo-linking";
import * as Notifications from "expo-notifications";
import { Stack, useRouter, useSegments } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useEffect, useState } from "react";
import { ActivityIndicator, StyleSheet, View } from "react-native";

import { AuthContext, useAuth, useAuthState } from "@/hooks/use-auth";
import { parseDeepLinkUrl, parsePushNotificationData, type DeepLinkTarget } from "@/lib/deep-links";

function AuthGate({ children }: { readonly children: React.ReactNode }) {
  const { status } = useAuth();
  const segments = useSegments();
  const router = useRouter();

  useEffect(() => {
    if (status === "loading") return;
    const inLogin = segments[0] === "login";
    if (status === "unauthenticated" && !inLogin) {
      router.replace("/login");
    } else if (status === "authenticated" && inLogin) {
      router.replace("/(tabs)");
    }
  }, [status, segments, router]);

  useEffect(() => {
    const navigateTarget = (target: DeepLinkTarget | null) => {
      if (!target || status !== "authenticated") return;
      if (target.route === "/task/[id]") {
        router.push({ pathname: "/task/[id]", params: { id: target.params.id } });
      } else if (target.route === "/approval/[id]") {
        router.push({
          pathname: "/approval/[id]",
          params: { id: target.params.id, ...(target.params.taskId ? { taskId: target.params.taskId } : {}) },
        });
      } else if (target.route === "/new") {
        router.push({ pathname: "/new", params: target.params });
      } else {
        router.push("/(tabs)/tasks");
      }
    };

    const linkSub = Linking.addEventListener("url", ({ url }) => {
      navigateTarget(parseDeepLinkUrl(url));
    });
    const pushSub = Notifications.addNotificationResponseReceivedListener((response) => {
      const data = response.notification.request.content.data as Record<string, unknown>;
      navigateTarget(parsePushNotificationData(data));
    });

    return () => {
      linkSub.remove();
      pushSub.remove();
    };
  }, [status, router]);

  if (status === "loading") {
    return (
      <View style={styles.loader}>
        <ActivityIndicator size="large" color="#1D4ED8" />
      </View>
    );
  }

  return <>{children}</>;
}

export default function RootLayout() {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: 1, staleTime: 10_000 },
        },
      }),
  );
  const auth = useAuthState();

  return (
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider value={auth}>
        <StatusBar style="auto" />
        <AuthGate>
          <Stack screenOptions={{ headerShown: false }}>
            <Stack.Screen name="(tabs)" />
            <Stack.Screen name="login" />
            <Stack.Screen name="new" options={{ presentation: "modal", headerShown: true }} />
            <Stack.Screen name="task/[id]" options={{ headerShown: true }} />
            <Stack.Screen name="approval/[id]" options={{ presentation: "modal", headerShown: true }} />
          </Stack>
        </AuthGate>
      </AuthContext.Provider>
    </QueryClientProvider>
  );
}

const styles = StyleSheet.create({
  loader: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "#F8FAFC",
  },
});
