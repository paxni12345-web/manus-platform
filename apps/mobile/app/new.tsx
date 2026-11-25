import type { TaskMode } from "@agent/contracts";
import * as DocumentPicker from "expo-document-picker";
import { Stack, useLocalSearchParams, useRouter } from "expo-router";
import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";

import { ErrorBanner } from "@/components/ErrorBanner";
import { useAuth } from "@/hooks/use-auth";
import { useCreateTask } from "@/hooks/use-tasks";
import { apiClient } from "@/lib/api-client";

const TEMPLATES = [
  { id: "research", th: "วิจัยและสรุปตลาด", en: "Market Research Summary" },
  { id: "report", th: "วิเคราะห์ข้อมูลและทำรายงาน", en: "Data Analysis & Report" },
  { id: "code", th: "ตรวจสอบโค้ดและแก้บั๊ก", en: "Code Review & Bug Fix" },
] as const;

export default function NewTaskScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ prompt?: string }>();
  const { locale } = useAuth();
  const createTask = useCreateTask();

  const [prompt, setPrompt] = useState(params.prompt ?? "");
  const [mode, setMode] = useState<TaskMode>("fast");
  const [attachments, setAttachments] = useState<Array<{ id: string; name: string }>>([]);
  const [error, setError] = useState<string | null>(null);

  const handleAttach = async () => {
    const picked = await DocumentPicker.getDocumentAsync({ multiple: false });
    if (picked.canceled || !picked.assets[0]) return;
    const asset = picked.assets[0];
    try {
      const presigned = await apiClient.requestUpload({
        filename: asset.name,
        mime: asset.mimeType ?? "application/octet-stream",
        size: asset.size ?? 0,
      });
      await apiClient.completeUpload(presigned.file_id);
      setAttachments((prev) => [...prev, { id: presigned.file_id, name: asset.name }]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    }
  };

  const handleSubmit = async () => {
    const trimmed = prompt.trim();
    if (!trimmed) return;
    setError(null);
    try {
      const task = await createTask.mutateAsync({
        prompt: trimmed,
        mode,
        attachments: attachments.map((a) => a.id),
      });
      router.replace({ pathname: "/task/[id]", params: { id: task.id } });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create task");
    }
  };

  return (
    <ScrollView testID="new-task-screen" contentContainerStyle={styles.container}>
      <Stack.Screen options={{ title: locale === "th" ? "สร้างงานใหม่" : "New Task" }} />
      <ErrorBanner message={error} locale={locale} />

      <Text style={styles.label}>{locale === "th" ? "คำสั่งงาน" : "Task Prompt"}</Text>
      <TextInput
        testID="new-task-prompt"
        style={styles.input}
        multiline
        numberOfLines={5}
        value={prompt}
        onChangeText={setPrompt}
        placeholder={locale === "th" ? "อธิบายงานที่ต้องการให้ทำ..." : "Describe what you need..."}
        placeholderTextColor="#94A3B8"
      />

      <Text style={styles.label}>{locale === "th" ? "เทมเพลตด่วน" : "Quick Templates"}</Text>
      <View style={styles.templates}>
        {TEMPLATES.map((tpl) => {
          const text = locale === "th" ? tpl.th : tpl.en;
          return (
            <Pressable
              key={tpl.id}
              style={styles.chip}
              onPress={() => setPrompt(text)}
            >
              <Text style={styles.chipText}>{text}</Text>
            </Pressable>
          );
        })}
      </View>

      <Text style={styles.label}>{locale === "th" ? "โหมดการทำงาน" : "Execution Mode"}</Text>
      <View style={styles.modes}>
        {(["fast", "deep"] as const).map((m) => (
          <Pressable
            key={m}
            onPress={() => setMode(m)}
            style={[styles.modeBtn, mode === m && styles.modeActive]}
          >
            <Text style={[styles.modeText, mode === m && styles.modeActiveText]}>
              {m === "fast" ? (locale === "th" ? "เร็ว" : "Fast") : locale === "th" ? "ลึก" : "Deep"}
            </Text>
          </Pressable>
        ))}
      </View>

      <Pressable onPress={() => void handleAttach()} style={styles.attachBtn}>
        <Text style={styles.attachText}>
          {locale === "th" ? "+ แนบไฟล์" : "+ Attach File"} ({attachments.length})
        </Text>
      </Pressable>

      <Pressable
        testID="create-task-submit"
        accessibilityRole="button"
        disabled={createTask.isPending || !prompt.trim()}
        onPress={() => void handleSubmit()}
        style={[styles.submitBtn, (!prompt.trim() || createTask.isPending) && styles.submitDisabled]}
      >
        <Text style={styles.submitText}>
          {createTask.isPending
            ? locale === "th"
              ? "กำลังสร้าง..."
              : "Creating..."
            : locale === "th"
              ? "เริ่มงาน"
              : "Start Task"}
        </Text>
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 14, backgroundColor: "#F8FAFC" },
  label: { fontSize: 13, fontWeight: "700", color: "#334155" },
  input: {
    backgroundColor: "#FFFFFF",
    borderWidth: 1,
    borderColor: "#CBD5E1",
    borderRadius: 12,
    padding: 12,
    minHeight: 110,
    textAlignVertical: "top",
    fontSize: 15,
  },
  templates: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: {
    backgroundColor: "#EFF6FF",
    borderRadius: 999,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  chipText: { fontSize: 12, color: "#1D4ED8", fontWeight: "600" },
  modes: { flexDirection: "row", gap: 10 },
  modeBtn: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    backgroundColor: "#FFFFFF",
    alignItems: "center",
  },
  modeActive: { borderColor: "#1D4ED8", backgroundColor: "#EFF6FF" },
  modeText: { fontSize: 14, fontWeight: "600", color: "#334155" },
  modeActiveText: { color: "#1D4ED8" },
  attachBtn: {
    borderWidth: 1,
    borderColor: "#CBD5E1",
    borderStyle: "dashed",
    borderRadius: 10,
    paddingVertical: 12,
    alignItems: "center",
    backgroundColor: "#FFFFFF",
  },
  attachText: { fontSize: 14, color: "#475569", fontWeight: "600" },
  submitBtn: {
    backgroundColor: "#1D4ED8",
    borderRadius: 12,
    paddingVertical: 14,
    alignItems: "center",
  },
  submitDisabled: { backgroundColor: "#94A3B8" },
  submitText: { color: "#FFFFFF", fontSize: 15, fontWeight: "700" },
});
