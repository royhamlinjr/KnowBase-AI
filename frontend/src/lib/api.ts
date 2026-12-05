import { getToken } from "./auth";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type User = {
  id: string;
  email: string;
  full_name: string | null;
  created_at: string;
};

export type TokenResponse = {
  access_token: string;
  token_type: string;
  user: User;
};

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  withAuth = false
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }

  if (withAuth) {
    const token = getToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = (await res.json()) as { detail?: string | Array<{ msg?: string }> };
      if (typeof data.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data.detail) && data.detail[0]?.msg) {
        message = data.detail[0].msg;
      }
    } catch {
      // Fallback to generic HTTP error message
    }
    throw new ApiError(message, res.status);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}

export function registerUser(payload: {
  email: string;
  password: string;
  full_name?: string;
}): Promise<User> {
  return request<User>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function loginUser(payload: {
  email: string;
  password: string;
}): Promise<TokenResponse> {
  return request<TokenResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getCurrentUser(): Promise<User> {
  return request<User>("/api/v1/auth/me", { method: "GET" }, true);
}

export type DocumentStatus = "pending" | "processing" | "completed" | "failed";

export type DocumentItem = {
  id: string;
  user_id: string;
  filename: string;
  file_type: string;
  file_size: number;
  storage_key: string;
  status: DocumentStatus;
  error_message: string | null;
  page_count: number | null;
  created_at: string;
};

export function listDocuments(): Promise<DocumentItem[]> {
  return request<DocumentItem[]>("/api/v1/documents", { method: "GET" }, true);
}

export function deleteDocument(documentId: string): Promise<void> {
  return request<void>(`/api/v1/documents/${documentId}`, { method: "DELETE" }, true);
}

export function uploadDocumentWithProgress(
  file: File,
  onProgress?: (percent: number) => void
): Promise<DocumentItem> {
  return new Promise((resolve, reject) => {
    const token = getToken();
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/api/v1/documents/upload`);
    if (token) {
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    }

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as DocumentItem);
        } catch {
          reject(new ApiError("Invalid response from server.", xhr.status));
        }
        return;
      }

      let message = `Upload failed (${xhr.status})`;
      try {
        const data = JSON.parse(xhr.responseText) as { detail?: string };
        if (typeof data.detail === "string") {
          message = data.detail;
        }
      } catch {
        // Keep generic message
      }
      reject(new ApiError(message, xhr.status));
    };

    xhr.onerror = () => {
      reject(new ApiError("Unable to reach the server. Please try again.", 0));
    };

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}

export type Citation = {
  document_id: string;
  filename: string;
  page_number: number | null;
  section_title: string | null;
  location_label: string;
  snippet: string;
};

export type ConversationItem = {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
};

export type MessageItem = {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  sources: Citation[] | null;
  created_at: string;
};

export type AskResponse = {
  user_message: MessageItem;
  assistant_message: MessageItem;
};

export function listConversations(): Promise<ConversationItem[]> {
  return request<ConversationItem[]>("/api/v1/conversations", { method: "GET" }, true);
}

export function createConversation(title?: string): Promise<ConversationItem> {
  return request<ConversationItem>(
    "/api/v1/conversations",
    {
      method: "POST",
      body: JSON.stringify(title ? { title } : {}),
    },
    true
  );
}

export function deleteConversation(conversationId: string): Promise<void> {
  return request<void>(`/api/v1/conversations/${conversationId}`, { method: "DELETE" }, true);
}

export function listConversationMessages(conversationId: string): Promise<MessageItem[]> {
  return request<MessageItem[]>(
    `/api/v1/conversations/${conversationId}/messages`,
    { method: "GET" },
    true
  );
}

export function askInConversation(
  conversationId: string,
  question: string
): Promise<AskResponse> {
  return request<AskResponse>(
    `/api/v1/conversations/${conversationId}/ask`,
    {
      method: "POST",
      body: JSON.stringify({ question }),
    },
    true
  );
}

export type DashboardStats = {
  total_documents: number;
  processed_documents: number;
  total_conversations: number;
  recent_documents: DocumentItem[];
  recent_conversations: ConversationItem[];
};

export function getDashboardStats(): Promise<DashboardStats> {
  return request<DashboardStats>("/api/v1/dashboard/stats", { method: "GET" }, true);
}
