export const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000/api';

export type Task = {
  id: string;
  paper_id: string | null;
  kind: string;
  status: string;
  message: string;
  progress: number;
  created_at: string;
  updated_at: string;
};

export type Paper = {
  id: string;
  title: string;
  authors: string;
  year: number | null;
  venue: string;
  arxiv_id: string | null;
  abstract: string;
  status: string;
  has_pdf: boolean;
  created_at: string;
  updated_at: string;
};

export type PaperDetail = Paper & {
  note_markdown: string | null;
  concepts: Array<{ id: string; name: string; definition: string }>;
};

export type PaperUpdate = {
  title?: string;
  authors?: string;
  year?: number | null;
  venue?: string;
  abstract?: string;
  arxiv_id?: string | null;
};

export type Concept = {
  id: string;
  name: string;
  definition: string;
  explanation: string;
  category: string;
  aliases: string;
  paper_count: number;
  created_at: string;
};

export type ConceptDetail = Concept & {
  papers: Array<{ id: string; title: string; year: number | null }>;
};

export type GraphNode = {
  id: string;
  label: string;
  type: 'paper' | 'concept';
  meta?: string;
  aliases?: string;
  degree: number;
  shared: boolean;
};

export type GraphEdge = {
  id: string;
  source: string;
  target: string;
  source_label: string;
  source_type: 'paper' | 'concept';
  target_label: string;
  target_type: 'paper' | 'concept';
  relation: string;
  weight: number;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    const body = await res.text();
    throw new Error(body || `HTTP ${res.status}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  importArxiv: (url: string) =>
    request<Task>('/papers/import/arxiv', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    }),
  importPdf: (file: File) => {
    const data = new FormData();
    data.append('file', file);
    return request<Task>('/papers/import/pdf', { method: 'POST', body: data });
  },
  getTask: (id: string) => request<Task>(`/tasks/${id}`),
  createDemoPaper: () => request<Paper>('/papers/demo', { method: 'POST' }),
  listPapers: () => request<Paper[]>('/papers'),
  getPaper: (id: string) => request<PaperDetail>(`/papers/${id}`),
  updatePaper: (id: string, paper: PaperUpdate) =>
    request<PaperDetail>(`/papers/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(paper),
    }),
  deletePaper: (id: string) =>
    request<void>(`/papers/${id}`, { method: 'DELETE' }),
  regeneratePaper: (id: string) =>
    request<Task>(`/papers/${id}/regenerate`, { method: 'POST' }),
  paperPdfUrl: (id: string) => `${API_BASE}/papers/${id}/pdf`,
  listConcepts: () => request<Concept[]>('/concepts'),
  getConcept: (id: string) => request<ConceptDetail>(`/concepts/${id}`),
  getGraph: () => request<{ nodes: GraphNode[]; edges: GraphEdge[] }>('/graph'),
  askPaper: (paperId: string, question: string) =>
    request<{ answer: string; session_id: string }>(`/qa/papers/${paperId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    }),
};
