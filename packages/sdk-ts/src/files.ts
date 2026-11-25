export interface FileRef {
  id: string;
  filename: string;
  mime: string;
  size_bytes: number;
  sha256?: string | null;
  created_at?: string | null;
}

export interface SignedUrl {
  url: string;
  expires_at?: string | null;
}

export interface PresignedUpload {
  file_id: string;
  upload_url: string;
  headers?: Record<string, string>;
}

export interface UploadBytesInput {
  filename: string;
  content: Uint8Array | string;
  mime?: string;
  taskId?: string;
}

export interface FileTransport {
  requestJson<T>(
    method: string,
    path: string,
    options?: {
      json?: unknown;
      body?: Uint8Array;
      params?: Record<string, string>;
      headers?: Record<string, string>;
    },
  ): Promise<T>;
  requestBytes(
    method: string,
    path: string,
    options?: { params?: Record<string, string> },
  ): Promise<Uint8Array>;
}

async function sha256Hex(bytes: Uint8Array): Promise<string> {
  const digest = await globalThis.crypto.subtle.digest(
    "SHA-256",
    bytes as unknown as BufferSource,
  );
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export class FilesResource {
  private readonly transport: FileTransport;

  constructor(transport: FileTransport) {
    this.transport = transport;
  }

  async list(
    taskId: string,
    options: { deliverablesOnly?: boolean } = {},
  ): Promise<FileRef[]> {
    const params = options.deliverablesOnly
      ? { deliverables_only: "true" }
      : undefined;
    const res = await this.transport.requestJson<{ files?: FileRef[] }>(
      "GET",
      `/v1/tasks/${taskId}/files`,
      { params },
    );
    return res.files ?? [];
  }

  async getDownloadUrl(fileId: string): Promise<SignedUrl> {
    return this.transport.requestJson<SignedUrl>("GET", `/v1/files/${fileId}`);
  }

  async download(fileId: string): Promise<Uint8Array> {
    return this.transport.requestBytes("GET", `/v1/files/${fileId}`, {
      params: { download: "true" },
    });
  }

  async uploadBytes(input: UploadBytesInput): Promise<FileRef> {
    const mime = input.mime ?? "application/octet-stream";
    const bytes =
      typeof input.content === "string"
        ? new TextEncoder().encode(input.content)
        : input.content;

    const pre = await this.transport.requestJson<PresignedUpload>(
      "POST",
      "/v1/uploads",
      {
        json: {
          filename: input.filename,
          mime,
          size_bytes: bytes.byteLength,
        },
      },
    );

    await this.transport.requestJson<unknown>(
      "PUT",
      `/v1/uploads/${pre.file_id}/bytes`,
      {
        body: bytes,
        headers: { "Content-Type": mime },
      },
    );

    const hash = await sha256Hex(bytes);
    const params = input.taskId ? { task_id: input.taskId } : undefined;
    return this.transport.requestJson<FileRef>(
      "POST",
      `/v1/uploads/${pre.file_id}/complete`,
      {
        json: { sha256: hash },
        params,
      },
    );
  }
}
