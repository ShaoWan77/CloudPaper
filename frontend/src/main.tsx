import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ReactMarkdown from 'react-markdown';
import { BookOpen, Brain, Cloud, Edit3, FileText, GitBranch, Home, Library, Send, Trash2, Upload } from 'lucide-react';
import { api, Concept, ConceptDetail, Paper, PaperDetail, PaperUpdate, Task } from './api/client';
import './styles/app.css';

type View = 'home' | 'papers' | 'paper' | 'concepts' | 'concept' | 'graph';

function App() {
  const [view, setView] = useState<View>('home');
  const [selectedPaperId, setSelectedPaperId] = useState<string | null>(null);
  const [selectedConceptId, setSelectedConceptId] = useState<string | null>(null);

  const openPaper = (id: string) => {
    setSelectedPaperId(id);
    setView('paper');
  };

  const openConcept = (id: string) => {
    setSelectedConceptId(id);
    setView('concept');
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><Cloud size={26} /> CloudPaper</div>
        <button className={view === 'home' ? 'active' : ''} onClick={() => setView('home')}><Home size={18} /> 首页</button>
        <button className={view === 'papers' ? 'active' : ''} onClick={() => setView('papers')}><Library size={18} /> 论文库</button>
        <button className={view === 'concepts' ? 'active' : ''} onClick={() => setView('concepts')}><Brain size={18} /> 概念库</button>
        <button className={view === 'graph' ? 'active' : ''} onClick={() => setView('graph')}><GitBranch size={18} /> 关系图</button>
      </aside>
      <main className="main">
        {view === 'home' && <HomePage onOpenPaper={openPaper} />}
        {view === 'papers' && <PaperLibrary onOpenPaper={openPaper} />}
        {view === 'paper' && selectedPaperId && <PaperPage paperId={selectedPaperId} onOpenConcept={openConcept} onDeleted={() => setView('papers')} />}
        {view === 'concepts' && <ConceptLibrary onOpenConcept={openConcept} />}
        {view === 'concept' && selectedConceptId && <ConceptPage conceptId={selectedConceptId} onOpenPaper={openPaper} />}
        {view === 'graph' && <GraphPage />}
      </main>
    </div>
  );
}

function HomePage({ onOpenPaper }: { onOpenPaper: (id: string) => void }) {
  const [url, setUrl] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [task, setTask] = useState<Task | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!task || ['completed', 'failed'].includes(task.status)) return;
    const timer = setInterval(async () => {
      const next = await api.getTask(task.id);
      setTask(next);
      if (next.status === 'completed' && next.paper_id) onOpenPaper(next.paper_id);
    }, 1200);
    return () => clearInterval(timer);
  }, [task, onOpenPaper]);

  const submitArxiv = async () => {
    setError('');
    setTask(null);
    try {
      setTask(await api.importArxiv(url));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const createDemo = async () => {
    setError('');
    try {
      const paper = await api.createDemoPaper();
      onOpenPaper(paper.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const submitPdf = async () => {
    if (!file) return;
    setError('');
    setTask(null);
    try {
      setTask(await api.importPdf(file));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <div className="page">
      <section className="hero">
        <div>
          <p className="eyebrow">Cloud Computing Course Project</p>
          <h1>云端论文笔记知识库</h1>
          <p>输入 arXiv 链接或上传 PDF，系统自动生成结构化论文笔记、概念库与知识关系图，并支持基于单篇论文的智能问答。</p>
        </div>
        <div className="hero-card">
          <BookOpen size={38} />
          <b>Obsidian-like Paper Knowledge Base</b>
          <span>异步解析 · 概念抽取 · 图谱浏览 · 论文问答</span>
        </div>
      </section>

      <section className="grid two">
        <div className="card">
          <h2>输入 arXiv 链接</h2>
          <div className="input-row">
            <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://arxiv.org/abs/2402.02063" />
            <button onClick={submitArxiv}>解析论文</button>
          </div>
        </div>
        <div className="card">
          <h2>上传 PDF</h2>
          <p className="muted">选择 PDF 后点击上传，系统会立即开始解析并自动生成笔记。</p>
          <div className="input-row">
            <input type="file" accept="application/pdf" onChange={(e) => setFile(e.target.files?.[0] || null)} />
            <button onClick={submitPdf} disabled={!file}><Upload size={16} /> 上传并解析</button>
          </div>
        </div>
      </section>

      <section className="card demo-card">
        <div>
          <h2>无网络演示模式</h2>
          <p>生成一篇内置云计算示例论文，用于展示笔记、概念库、图谱和问答链路。</p>
        </div>
        <button onClick={createDemo}>生成示例论文</button>
      </section>

      {task && <TaskStatus task={task} />}
      {error && <div className="error">{error}</div>}
    </div>
  );
}

function TaskStatus({ task }: { task: Task }) {
  return (
    <div className="card task-card">
      <div className="row-between"><h2>解析任务</h2><span className={`badge ${task.status}`}>{task.status}</span></div>
      <div className="progress"><div style={{ width: `${task.progress}%` }} /></div>
      <p>{task.message}</p>
      {task.status === 'completed' && <p className="muted">解析完成，正在打开论文笔记...</p>}
      {task.status === 'failed' && <p className="error">解析失败：{task.message}</p>}
    </div>
  );
}

function PaperLibrary({ onOpenPaper }: { onOpenPaper: (id: string) => void }) {
  const [papers, setPapers] = useState<Paper[]>([]);
  const [query, setQuery] = useState('');
  const [error, setError] = useState('');

  const loadPapers = () => api.listPapers().then(setPapers).catch((err) => setError(err instanceof Error ? err.message : String(err)));

  useEffect(() => { loadPapers(); }, []);

  const deletePaper = async (paper: Paper) => {
    if (!window.confirm(`确定删除《${paper.title}》吗？相关概念中不再被其他论文使用的也会一起删除。`)) return;
    setError('');
    try {
      await api.deletePaper(paper.id);
      setPapers((items) => items.filter((item) => item.id !== paper.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const filtered = useMemo(() => {
    const q = query.toLowerCase();
    return papers.filter((p) => [p.title, p.authors, p.abstract].join(' ').toLowerCase().includes(q));
  }, [papers, query]);

  return (
    <div className="page">
      <div className="row-between"><h1>论文库</h1><input className="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="搜索标题 / 作者 / 摘要" /></div>
      {error && <div className="error">{error}</div>}
      <div className="paper-list">
        {filtered.map((paper) => (
          <article className="paper-card" key={paper.id} onClick={() => onOpenPaper(paper.id)}>
            <div className="row-between">
              <h2>{paper.title}</h2>
              <div className="actions" onClick={(e) => e.stopPropagation()}>
                <span className={`badge ${paper.status}`}>{paper.status}</span>
                <button className="danger ghost" onClick={() => deletePaper(paper)}><Trash2 size={15} /> 删除</button>
              </div>
            </div>
            <p>{paper.authors || 'Unknown Authors'} · {paper.year || 'Unknown Year'} · {paper.venue}</p>
            <small>{paper.abstract?.slice(0, 260)}</small>
          </article>
        ))}
      </div>
    </div>
  );
}

function PaperPage({ paperId, onOpenConcept, onDeleted }: { paperId: string; onOpenConcept: (id: string) => void; onDeleted: () => void }) {
  const [paper, setPaper] = useState<PaperDetail | null>(null);
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<PaperUpdate>({});
  const [error, setError] = useState('');

  const loadPaper = () => api.getPaper(paperId).then((item) => {
    setPaper(item);
    setForm({
      title: item.title,
      authors: item.authors,
      year: item.year,
      venue: item.venue,
      abstract: item.abstract,
      arxiv_id: item.arxiv_id,
    });
  }).catch((err) => setError(err instanceof Error ? err.message : String(err)));

  useEffect(() => { loadPaper(); }, [paperId]);

  const ask = async () => {
    if (!question.trim()) return;
    const res = await api.askPaper(paperId, question);
    setAnswer(res.answer);
  };

  const savePaper = async () => {
    setError('');
    try {
      const updated = await api.updatePaper(paperId, {
        title: form.title || '',
        authors: form.authors || '',
        year: form.year === null || form.year === undefined ? null : Number(form.year),
        venue: form.venue || '',
        abstract: form.abstract || '',
        arxiv_id: form.arxiv_id || null,
      });
      setPaper(updated);
      setEditing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const deletePaper = async () => {
    if (!paper) return;
    if (!window.confirm(`确定删除《${paper.title}》吗？相关概念中不再被其他论文使用的也会一起删除。`)) return;
    setError('');
    try {
      await api.deletePaper(paper.id);
      onDeleted();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  if (!paper) return <div className="page">Loading...</div>;

  return (
    <div className="paper-detail">
      <section className="note-panel card">
        <div className="row-between">
          <h1>{paper.title}</h1>
          <div className="actions">
            <span className={`badge ${paper.status}`}>{paper.status}</span>
            <button className="ghost" onClick={() => setEditing(true)}><Edit3 size={15} /> 编辑</button>
            <button className="danger ghost" onClick={deletePaper}><Trash2 size={15} /> 删除</button>
          </div>
        </div>
        <p className="muted">{paper.authors || 'Unknown Authors'} · {paper.year || 'Unknown Year'} · {paper.venue}</p>
        {error && <div className="error">{error}</div>}
        {editing && (
          <div className="edit-panel">
            <label>论文名称<input value={form.title || ''} onChange={(e) => setForm({ ...form, title: e.target.value })} /></label>
            <label>作者<input value={form.authors || ''} onChange={(e) => setForm({ ...form, authors: e.target.value })} /></label>
            <label>年份<input type="number" value={form.year ?? ''} onChange={(e) => setForm({ ...form, year: e.target.value ? Number(e.target.value) : null })} /></label>
            <label>会议 / 来源<input value={form.venue || ''} onChange={(e) => setForm({ ...form, venue: e.target.value })} /></label>
            <label>arXiv ID<input value={form.arxiv_id || ''} onChange={(e) => setForm({ ...form, arxiv_id: e.target.value })} /></label>
            <label className="wide">摘要<textarea value={form.abstract || ''} onChange={(e) => setForm({ ...form, abstract: e.target.value })} /></label>
            <div className="actions wide">
              <button onClick={savePaper}>保存修改</button>
              <button className="ghost" onClick={() => setEditing(false)}>取消</button>
            </div>
          </div>
        )}
        <div className="markdown"><ReactMarkdown>{paper.note_markdown || '暂无笔记'}</ReactMarkdown></div>
      </section>
      <aside className="right-panel">
        <div className="card">
          <h2>相关概念</h2>
          <div className="chips">
            {paper.concepts.length === 0 && <span className="muted">暂无相关概念</span>}
            {paper.concepts.map((c) => (
              <button key={c.id} className="chip concept-link" onClick={() => onOpenConcept(c.id)}>{c.name}</button>
            ))}
          </div>
        </div>
        <div className="card qa-box">
          <h2>论文问答</h2>
          <textarea value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="例如：这篇论文的核心贡献是什么？" />
          <button onClick={ask}><Send size={16} /> 提问</button>
          {answer && <pre className="answer">{answer}</pre>}
        </div>
      </aside>
    </div>
  );
}

function ConceptLibrary({ onOpenConcept }: { onOpenConcept: (id: string) => void }) {
  const [concepts, setConcepts] = useState<Concept[]>([]);
  useEffect(() => { api.listConcepts().then(setConcepts); }, []);
  return (
    <div className="page">
      <h1>概念库</h1>
      <div className="concept-grid">
        {concepts.map((concept) => (
          <div className="card concept-card" key={concept.id} onClick={() => onOpenConcept(concept.id)}>
            <h2>{concept.name}</h2>
            <p>{concept.definition}</p>
            <span className="chip">{concept.category}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function ConceptPage({ conceptId, onOpenPaper }: { conceptId: string; onOpenPaper: (id: string) => void }) {
  const [concept, setConcept] = useState<ConceptDetail | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.getConcept(conceptId)
      .then(setConcept)
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, [conceptId]);

  if (error) return <div className="page"><div className="error">{error}</div></div>;
  if (!concept) return <div className="page">Loading...</div>;

  return (
    <div className="page">
      <section className="card">
        <div className="row-between">
          <h1>{concept.name}</h1>
          <span className="chip">{concept.category}</span>
        </div>
        <h2>定义</h2>
        <p>{concept.definition || '暂无定义'}</p>
        <h2>解释</h2>
        <p>{concept.explanation || concept.definition || '暂无解释'}</p>
      </section>
      <section className="card related-papers">
        <h2>关联论文</h2>
        {concept.papers.length === 0 && <p className="muted">暂无关联论文</p>}
        {concept.papers.map((paper) => (
          <button key={paper.id} className="paper-link" onClick={() => onOpenPaper(paper.id)}>
            <FileText size={16} /> {paper.title} {paper.year ? `(${paper.year})` : ''}
          </button>
        ))}
      </section>
    </div>
  );
}

function GraphPage() {
  const [graph, setGraph] = useState<{ nodes: any[]; edges: any[] }>({ nodes: [], edges: [] });
  useEffect(() => { api.getGraph().then(setGraph); }, []);
  return (
    <div className="page">
      <h1>关系图</h1>
      <div className="graph card">
        {graph.nodes.map((node, idx) => (
          <div key={node.id} className={`graph-node ${node.type}`} style={{ left: `${8 + (idx * 17) % 78}%`, top: `${12 + (idx * 23) % 70}%` }}>
            {node.label.slice(0, 28)}
          </div>
        ))}
      </div>
      <div className="card">
        <h2>关系边</h2>
        {graph.edges.map((edge) => <p key={edge.id}>{edge.source} --{edge.relation}--&gt; {edge.target}</p>)}
      </div>
    </div>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
