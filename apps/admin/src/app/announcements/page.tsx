"use client";

import { useEffect, useState } from "react";
import { Alert, Badge, Button, Select, Textarea } from "@agent/ui";
import { adminApi, type AnnouncementItem } from "../../lib/admin-api";
import { formatDateTime } from "../../lib/format";

const VARIANT_OPTIONS = [
  { value: "info", label: "Info" },
  { value: "warning", label: "Warning" },
  { value: "danger", label: "Danger" },
  { value: "success", label: "Success" },
];

export default function AdminAnnouncementsPage() {
  const [items, setItems] = useState<AnnouncementItem[]>([]);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [variant, setVariant] = useState<AnnouncementItem["variant"]>("info");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    adminApi
      .listAnnouncements()
      .then((res) => {
        if (active) setItems(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load announcements");
      });
    return () => {
      active = false;
    };
  }, []);

  const handlePublish = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !body.trim()) return;
    setSubmitting(true);
    try {
      const created = await adminApi.createAnnouncement({
        title: title.trim(),
        body: body.trim(),
        variant,
        active: true,
      });
      setItems((prev) => [created, ...prev]);
      setTitle("");
      setBody("");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-xl font-bold text-text">User Announcements</h1>
        <p className="text-xs text-text-muted">Publish global banner announcements to end users.</p>
      </header>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <form
        onSubmit={(e) => void handlePublish(e)}
        className="space-y-3 rounded-lg border border-border bg-surface-elevated p-4 shadow-panel"
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <label className="sm:col-span-2 block space-y-1 text-sm">
            <span className="font-medium text-text">Banner Title</span>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Scheduled maintenance window..."
              className="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-text"
              required
            />
          </label>
          <Select
            label="Severity"
            options={VARIANT_OPTIONS}
            value={variant}
            onChange={(val) => setVariant(val as AnnouncementItem["variant"])}
          />
        </div>

        <Textarea
          label="Message"
          value={body}
          onChange={setBody}
          placeholder="Details visible to all active sessions..."
          required
        />

        <div className="flex justify-end">
          <Button type="submit" loading={submitting}>
            Publish Banner
          </Button>
        </div>
      </form>

      <div className="space-y-2">
        {items.map((item) => (
          <div
            key={item.id}
            className="flex items-start justify-between gap-3 rounded-lg border border-border bg-surface-elevated p-3"
          >
            <div>
              <div className="flex items-center gap-2">
                <Badge variant={item.variant} size="sm">
                  {item.variant}
                </Badge>
                <span className="font-medium text-text">{item.title}</span>
              </div>
              <p className="mt-1 text-xs text-text-muted">{item.body}</p>
            </div>
            <span className="shrink-0 text-xs text-text-muted">
              {formatDateTime(item.created_at)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
