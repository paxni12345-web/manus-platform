/**
 * Account and security settings page managing profile, language, appearance theme, and navigation.
 *
 * Purpose: Provide user profile editing via ApiClient.updateMe alongside locale, theme, and API key links.
 * Constraints: Zero `any`, Thai/English i18n, reuses ThemeToggle & applyLocalePreference, < 190 LOC.
 */

"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity, ArrowRight, KeyRound, Save, User } from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useState, type FormEvent } from "react";

import { applyLocalePreference } from "@/components/layout/LanguageSwitcher";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { LOCALES, LOCALE_META, type Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { isFeatureEnabled } from "@/lib/feature-flags";
import { t } from "@/lib/i18n";
import { useAuthStore } from "@/stores/auth-store";
import { useUiStore } from "@/stores/ui-store";

/** Account profile, locale, theme, and security navigation page. */
export default function SettingsPage() {
  const locale = useUiStore((state) => state.locale);
  const setLocale = useUiStore((state) => state.setLocale);
  const user = useAuthStore((state) => state.user);
  const setUser = useAuthStore((state) => state.setUser);
  const { toast } = useToast();

  const meQuery = useQuery({
    queryKey: ["me"],
    queryFn: () => apiClient.getMe(),
    enabled: user === null,
    retry: false,
  });

  const activeUser = user ?? meQuery.data ?? null;

  const [name, setName] = useState(activeUser?.name ?? "");
  const [selectedLocale, setSelectedLocale] = useState<Locale>(activeUser?.locale ?? locale);
  const [saving, setSaving] = useState(false);

  const nameId = useId();
  const emailId = useId();
  const localeId = useId();

  useEffect(() => {
    if (meQuery.data && !user) {
      setUser(meQuery.data);
    }
  }, [meQuery.data, setUser, user]);

  useEffect(() => {
    if (activeUser) {
      setName(activeUser.name);
      setSelectedLocale(activeUser.locale);
    }
  }, [activeUser]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    try {
      setLocale(selectedLocale);
      applyLocalePreference(selectedLocale);
      const updated = await apiClient.updateMe({
        name: name.trim() || undefined,
        locale: selectedLocale,
      });
      setUser(updated);
      toast({ title: t("settings.saveSuccess", selectedLocale), variant: "success" });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : t("common.unknownError", locale),
        variant: "error",
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6 sm:px-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold text-text">{t("settings.title", locale)}</h1>
      </header>

      <section
        aria-labelledby="profile-heading"
        className="rounded-xl border border-border bg-surface p-5 shadow-panel"
      >
        <div className="mb-4 flex items-center gap-2">
          <User className="h-4 w-4 text-primary" aria-hidden="true" />
          <h2 id="profile-heading" className="text-base font-semibold text-text">
            {t("settings.profile", locale)}
          </h2>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor={nameId} className="block text-sm font-medium text-text">
                {t("settings.nameLabel", locale)}
              </label>
              <input
                id={nameId}
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor={emailId} className="block text-sm font-medium text-text">
                {t("settings.emailLabel", locale)}
              </label>
              <input
                id={emailId}
                type="email"
                readOnly
                value={activeUser?.email ?? ""}
                className="w-full rounded-md border border-border bg-surface-elevated px-3 py-2 text-sm text-text-muted focus:outline-none"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor={localeId} className="block text-sm font-medium text-text">
                {t("settings.languageLabel", locale)}
              </label>
              <select
                id={localeId}
                value={selectedLocale}
                onChange={(e) => setSelectedLocale(e.target.value as Locale)}
                className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:outline-none focus:ring-2 focus:ring-primary"
              >
                {LOCALES.map((item) => (
                  <option key={item} value={item}>
                    {LOCALE_META[item].nativeName}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <span className="block text-sm font-medium text-text">
                {t("settings.themeLabel", locale)}
              </span>
              <ThemeToggle locale={locale} />
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <Button
              type="submit"
              loading={saving}
              leftIcon={<Save className="h-4 w-4" aria-hidden="true" />}
            >
              {t("common.save", locale)}
            </Button>
          </div>
        </form>
      </section>

      <div className="grid gap-4 sm:grid-cols-2">
        <Link
          href="/settings/api-keys"
          className="flex items-center justify-between rounded-xl border border-border bg-surface p-4 text-text transition-colors hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          <span className="flex items-center gap-2.5 text-sm font-semibold">
            <KeyRound className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>{t("settings.apiKeys.title", locale)}</span>
          </span>
          <ArrowRight className="h-4 w-4 text-text-muted" aria-hidden="true" />
        </Link>

        <Link
          href="/usage"
          className="flex items-center justify-between rounded-xl border border-border bg-surface p-4 text-text transition-colors hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          <span className="flex items-center gap-2.5 text-sm font-semibold">
            <Activity className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>{t("settings.usage.title", locale)}</span>
          </span>
          <ArrowRight className="h-4 w-4 text-text-muted" aria-hidden="true" />
        </Link>

        {isFeatureEnabled("privacy") && (
          <Link
            href="/settings/privacy"
            className="flex items-center justify-between rounded-xl border border-border bg-surface p-4 text-text transition-colors hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <span className="text-sm font-semibold">Privacy &amp; Data</span>
            <ArrowRight className="h-4 w-4 text-text-muted" aria-hidden="true" />
          </Link>
        )}

        {isFeatureEnabled("connectors") && (
          <Link
            href="/settings/webhooks"
            className="flex items-center justify-between rounded-xl border border-border bg-surface p-4 text-text transition-colors hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <span className="text-sm font-semibold">Webhooks</span>
            <ArrowRight className="h-4 w-4 text-text-muted" aria-hidden="true" />
          </Link>
        )}
      </div>
    </div>
  );
}
