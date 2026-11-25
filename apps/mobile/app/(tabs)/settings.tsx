import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Switch, Text, View } from "react-native";

import { BudgetBar } from "@/components/BudgetBar";
import { LanguageSelect } from "@/components/LanguageSelect";
import { useAuth } from "@/hooks/use-auth";
import { usePush } from "@/hooks/use-push";
import { apiClient } from "@/lib/api-client";

export default function SettingsScreen() {
  const { user, locale, setLocale, signOut } = useAuth();
  const { permissionGranted, register } = usePush(false);
  const [darkTheme, setDarkTheme] = useState(false);

  const usageQuery = useQuery({
    queryKey: ["usage"],
    queryFn: () => apiClient.getUsage(),
  });

  return (
    <ScrollView testID="settings-screen" contentContainerStyle={styles.container}>
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>{locale === "th" ? "บัญชีผู้ใช้" : "Account"}</Text>
        <Text style={styles.value}>{user?.name ?? "-"}</Text>
        <Text style={styles.sub}>{user?.email ?? "-"}</Text>
      </View>

      {usageQuery.data ? (
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>{locale === "th" ? "การใช้งานรายเดือน" : "Monthly Usage"}</Text>
          <BudgetBar
            usedUsd={usageQuery.data.quota.monthly_used_usd}
            limitUsd={usageQuery.data.quota.monthly_limit_usd}
            locale={locale}
          />
        </View>
      ) : null}

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>{locale === "th" ? "ภาษา / Language" : "Language"}</Text>
        <LanguageSelect value={locale} onChange={(next) => void setLocale(next)} />
      </View>

      <View style={styles.section}>
        <View style={styles.row}>
          <Text style={styles.label}>{locale === "th" ? "โหมดมืด" : "Dark Theme"}</Text>
          <Switch value={darkTheme} onValueChange={setDarkTheme} />
        </View>

        <View style={styles.row}>
          <Text style={styles.label}>
            {locale === "th" ? "การแจ้งเตือน Push" : "Push Notifications"}
          </Text>
          <Switch
            value={permissionGranted}
            onValueChange={(val) => {
              if (val) void register();
            }}
          />
        </View>
      </View>

      <Pressable
        testID="logout-btn"
        accessibilityRole="button"
        onPress={() => void signOut()}
        style={styles.logoutBtn}
      >
        <Text style={styles.logoutText}>
          {locale === "th" ? "ออกจากระบบ" : "Sign Out"}
        </Text>
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 16, backgroundColor: "#F8FAFC" },
  section: {
    backgroundColor: "#FFFFFF",
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: "#E2E8F0",
    gap: 10,
  },
  sectionTitle: { fontSize: 13, fontWeight: "700", color: "#64748B" },
  value: { fontSize: 16, fontWeight: "700", color: "#0F172A" },
  sub: { fontSize: 13, color: "#475569" },
  row: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  label: { fontSize: 14, fontWeight: "500", color: "#0F172A" },
  logoutBtn: {
    backgroundColor: "#FEE2E2",
    borderRadius: 12,
    paddingVertical: 14,
    alignItems: "center",
  },
  logoutText: { color: "#B91C1C", fontSize: 15, fontWeight: "700" },
});
