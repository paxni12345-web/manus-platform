import { useState } from "react";
import { ActivityIndicator, Pressable, SafeAreaView, StyleSheet, Text, View } from "react-native";

import { ErrorBanner } from "@/components/ErrorBanner";
import { LanguageSelect } from "@/components/LanguageSelect";
import { useAuth } from "@/hooks/use-auth";

export default function LoginScreen() {
  const { locale, setLocale, signInWithOAuth, error } = useAuth();
  const [loadingProvider, setLoadingProvider] = useState<"google" | "github" | null>(null);

  const handleLogin = async (provider: "google" | "github") => {
    setLoadingProvider(provider);
    try {
      await signInWithOAuth(provider);
    } finally {
      setLoadingProvider(null);
    }
  };

  return (
    <SafeAreaView style={styles.safe}>
      <View testID="login-screen" style={styles.container}>
        <View style={styles.hero}>
          <Text style={styles.brand}>Manus</Text>
          <Text style={styles.subtitle}>
            {locale === "th"
              ? "ผู้ช่วย AI อัตโนมัติบนมือถือของคุณ"
              : "Your autonomous AI agent on mobile"}
          </Text>
        </View>

        <ErrorBanner message={error} locale={locale} />

        <View style={styles.buttons}>
          <Pressable
            testID="login-google"
            accessibilityRole="button"
            disabled={loadingProvider !== null}
            onPress={() => void handleLogin("google")}
            style={styles.primaryBtn}
          >
            {loadingProvider === "google" ? (
              <ActivityIndicator color="#FFFFFF" />
            ) : (
              <Text style={styles.primaryText}>
                {locale === "th" ? "เข้าสู่ระบบด้วย Google" : "Continue with Google"}
              </Text>
            )}
          </Pressable>

          <Pressable
            testID="login-github"
            accessibilityRole="button"
            disabled={loadingProvider !== null}
            onPress={() => void handleLogin("github")}
            style={styles.secondaryBtn}
          >
            {loadingProvider === "github" ? (
              <ActivityIndicator color="#0F172A" />
            ) : (
              <Text style={styles.secondaryText}>
                {locale === "th" ? "เข้าสู่ระบบด้วย GitHub" : "Continue with GitHub"}
              </Text>
            )}
          </Pressable>
        </View>

        <View style={styles.langBox}>
          <LanguageSelect value={locale} onChange={(next) => void setLocale(next)} />
        </View>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: "#F8FAFC" },
  container: { flex: 1, justifyContent: "center", padding: 24, gap: 24 },
  hero: { alignItems: "center", gap: 8 },
  brand: { fontSize: 34, fontWeight: "800", color: "#0F172A" },
  subtitle: { fontSize: 15, color: "#475569", textAlign: "center" },
  buttons: { gap: 12 },
  primaryBtn: {
    backgroundColor: "#1D4ED8",
    borderRadius: 12,
    paddingVertical: 14,
    alignItems: "center",
  },
  primaryText: { color: "#FFFFFF", fontSize: 15, fontWeight: "600" },
  secondaryBtn: {
    backgroundColor: "#FFFFFF",
    borderWidth: 1,
    borderColor: "#CBD5E1",
    borderRadius: 12,
    paddingVertical: 14,
    alignItems: "center",
  },
  secondaryText: { color: "#0F172A", fontSize: 15, fontWeight: "600" },
  langBox: { marginTop: 12 },
});
