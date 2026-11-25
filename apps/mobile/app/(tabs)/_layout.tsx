import { Tabs } from "expo-router";

import { useAuth } from "@/hooks/use-auth";

export default function TabsLayout() {
  const { locale } = useAuth();

  return (
    <Tabs
      screenOptions={{
        tabBarActiveTintColor: "#1D4ED8",
        tabBarInactiveTintColor: "#64748B",
        headerStyle: { backgroundColor: "#FFFFFF" },
        headerTitleStyle: { fontWeight: "700", color: "#0F172A" },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: locale === "th" ? "หน้าแรก" : "Home",
        }}
      />
      <Tabs.Screen
        name="tasks"
        options={{
          title: locale === "th" ? "งานทั้งหมด" : "Tasks",
        }}
      />
      <Tabs.Screen
        name="notifications"
        options={{
          title: locale === "th" ? "แจ้งเตือน" : "Alerts",
        }}
      />
      <Tabs.Screen
        name="settings"
        options={{
          title: locale === "th" ? "ตั้งค่า" : "Settings",
        }}
      />
    </Tabs>
  );
}
