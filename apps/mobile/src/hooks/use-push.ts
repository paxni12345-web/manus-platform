/**
 * Expo push notification registration and permission management hook.
 */

import Constants from "expo-constants";
import * as Notifications from "expo-notifications";
import { useCallback, useEffect, useState } from "react";
import { Platform } from "react-native";

import { apiClient } from "@/lib/api-client";
import { saveSecurePreference, TOKEN_STORAGE_KEYS } from "@/lib/secure-store";

export interface PushNotificationItem {
  readonly id: string;
  readonly title: string;
  readonly body: string;
  readonly receivedAt: string;
  readonly data: Record<string, unknown>;
}

export interface UsePushResult {
  readonly expoPushToken: string | null;
  readonly permissionGranted: boolean;
  readonly registering: boolean;
  readonly error: string | null;
  readonly notifications: readonly PushNotificationItem[];
  readonly register: () => Promise<string | null>;
}

export function usePush(autoRegister = false): UsePushResult {
  const [expoPushToken, setExpoPushToken] = useState<string | null>(null);
  const [permissionGranted, setPermissionGranted] = useState(false);
  const [registering, setRegistering] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notifications, setNotifications] = useState<PushNotificationItem[]>([]);

  const register = useCallback(async (): Promise<string | null> => {
    setRegistering(true);
    setError(null);
    try {
      const existing = await Notifications.getPermissionsAsync();
      let finalStatus = existing.status;
      if (finalStatus !== "granted") {
        const requested = await Notifications.requestPermissionsAsync();
        finalStatus = requested.status;
      }
      const granted = finalStatus === "granted";
      setPermissionGranted(granted);
      if (!granted) return null;

      const projectId = Constants.expoConfig?.extra?.eas?.projectId as string | undefined;
      const tokenResponse = await Notifications.getExpoPushTokenAsync(
        projectId ? { projectId } : undefined,
      );
      const token = tokenResponse.data;
      setExpoPushToken(token);
      await saveSecurePreference(TOKEN_STORAGE_KEYS.PUSH_TOKEN, token);

      const platform = Platform.OS === "ios" ? "ios" : "android";
      await apiClient.registerPushToken(token, platform).catch(() => undefined);
      return token;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to register push notifications");
      return null;
    } finally {
      setRegistering(false);
    }
  }, []);

  useEffect(() => {
    if (autoRegister) {
      void register();
    }
  }, [autoRegister, register]);

  useEffect(() => {
    const sub = Notifications.addNotificationReceivedListener((notification) => {
      const content = notification.request.content;
      setNotifications((prev) => [
        {
          id: notification.request.identifier,
          title: content.title ?? "Manus",
          body: content.body ?? "",
          receivedAt: new Date().toISOString(),
          data: (content.data as Record<string, unknown>) ?? {},
        },
        ...prev,
      ]);
    });
    return () => sub.remove();
  }, []);

  return {
    expoPushToken,
    permissionGranted,
    registering,
    error,
    notifications,
    register,
  };
}
