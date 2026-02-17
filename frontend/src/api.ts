const API = import.meta.env.VITE_API_URL || '';

export interface TokenResponse {
  token: string;
  url: string;
  room: string;
  identity: string;
}

export async function getToken(room?: string, identity?: string): Promise<TokenResponse> {
  const res = await fetch(`${API}/api/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ room, identity }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getPrompt(): Promise<string> {
  const res = await fetch(`${API}/api/prompt`);
  if (!res.ok) throw new Error(await res.text());
  const data = await res.json();
  return data.prompt ?? '';
}

export async function setPrompt(prompt: string): Promise<void> {
  const res = await fetch(`${API}/api/prompt`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt }),
  });
  if (!res.ok) throw new Error(await res.text());
}

export interface DocItem {
  doc_id: string;
  filename: string;
}

export async function getDocuments(): Promise<DocItem[]> {
  const res = await fetch(`${API}/api/documents`);
  if (!res.ok) throw new Error(await res.text());
  const data = await res.json();
  return data.documents ?? [];
}

export async function uploadDocument(file: File): Promise<{ doc_id: string; filename: string; chunks: number }> {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`${API}/api/documents/upload`, {
    method: 'POST',
    body: form,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function deleteDocument(docId: string): Promise<void> {
  const res = await fetch(`${API}/api/documents/${docId}`, { method: 'DELETE' });
  if (!res.ok) throw new Error(await res.text());
}
