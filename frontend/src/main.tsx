import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ReactMarkdown from 'react-markdown';
import { BookOpen, Brain, Cloud, Edit3, FileText, GitBranch, Home, Library, RefreshCw, Send, Trash2, Upload } from 'lucide-react';
import { api, Concept, ConceptDetail, GraphEdge, GraphNode, Paper, PaperDetail, PaperUpdate, Task } from './api/client';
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
        {view === 'graph' && <GraphPage onOpenPaper={openPaper} onOpenConcept={openConcept} />}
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
  const [contentMode, setContentMode] = useState<'note' | 'pdf'>('note');
  const [form, setForm] = useState<PaperUpdate>({});
  const [regenTask, setRegenTask] = useState<Task | null>(null);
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

  useEffect(() => {
    if (!regenTask || ['completed', 'failed'].includes(regenTask.status)) return;
    const timer = setInterval(async () => {
      try {
        const next = await api.getTask(regenTask.id);
        setRegenTask(next);
        if (next.status === 'completed') {
          await loadPaper();
          setContentMode('note');
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      }
    }, 1200);
    return () => clearInterval(timer);
  }, [regenTask]);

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

  const regeneratePaper = async () => {
    if (!paper) return;
    if (!window.confirm(`确定重新生成《${paper.title}》的笔记吗？旧概念关系会先被清理，再根据新笔记重建。`)) return;
    setError('');
    try {
      const task = await api.regeneratePaper(paper.id);
      setRegenTask(task);
      setPaper({ ...paper, status: 'processing' });
      setContentMode('note');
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
            <button className="ghost" onClick={regeneratePaper} disabled={!!regenTask && !['completed', 'failed'].includes(regenTask.status)}><RefreshCw size={15} /> 重新生成</button>
            <button className="danger ghost" onClick={deletePaper}><Trash2 size={15} /> 删除</button>
          </div>
        </div>
        <p className="muted">{paper.authors || 'Unknown Authors'} · {paper.year || 'Unknown Year'} · {paper.venue}</p>
        <div className="reader-tabs">
          <button className={contentMode === 'note' ? '' : 'ghost'} onClick={() => setContentMode('note')}>论文笔记</button>
          <button className={contentMode === 'pdf' ? '' : 'ghost'} onClick={() => setContentMode('pdf')} disabled={!paper.has_pdf}>阅读 PDF</button>
          {!paper.has_pdf && <span className="muted">这篇论文暂无本地 PDF</span>}
        </div>
        {error && <div className="error">{error}</div>}
        {regenTask && <TaskStatus task={regenTask} />}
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
        {contentMode === 'note' && <div className="markdown"><ReactMarkdown>{paper.note_markdown || '暂无笔记'}</ReactMarkdown></div>}
        {contentMode === 'pdf' && paper.has_pdf && (
          <div className="pdf-reader">
            <iframe src={api.paperPdfUrl(paper.id)} title={`${paper.title} PDF`} />
          </div>
        )}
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
            <div className="chips">
              <span className="chip">{concept.category}</span>
              {concept.paper_count >= 2 && <span className="chip shared-chip">共享概念 · {concept.paper_count} 篇论文</span>}
            </div>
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
          <div className="chips">
            <span className="chip">{concept.category}</span>
            {concept.paper_count >= 2 && <span className="chip shared-chip">共享概念 · {concept.paper_count} 篇论文</span>}
          </div>
        </div>
        {concept.aliases && <p className="muted">别名：{concept.aliases.split('|').join('、')}</p>}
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

function GraphPage({ onOpenPaper, onOpenConcept }: { onOpenPaper: (id: string) => void; onOpenConcept: (id: string) => void }) {
  const [graph, setGraph] = useState<{ nodes: GraphNode[]; edges: GraphEdge[] }>({ nodes: [], edges: [] });
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [filter, setFilter] = useState<'all' | 'paper' | 'concept'>('all');
  const [error, setError] = useState('');

  useEffect(() => {
    api.getGraph()
      .then((data) => {
        setGraph(data);
        setSelectedId(data.nodes[0]?.id || null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, []);

  const nodeMap = useMemo(() => new Map(graph.nodes.map((node) => [node.id, node])), [graph.nodes]);
  const selectedNode = selectedId ? nodeMap.get(selectedId) || null : null;
  const selectedEdges = useMemo(() => {
    if (!selectedId) return graph.edges;
    return graph.edges.filter((edge) => edge.source === selectedId || edge.target === selectedId);
  }, [graph.edges, selectedId]);
  const relatedIds = useMemo(() => {
    const ids = new Set<string>();
    selectedEdges.forEach((edge) => {
      ids.add(edge.source);
      ids.add(edge.target);
    });
    return ids;
  }, [selectedEdges]);

  const layoutNodes = useMemo(() => {
    const papers = graph.nodes.filter((node) => node.type === 'paper');
    const concepts = graph.nodes.filter((node) => node.type === 'concept');
    const place = (items: GraphNode[], centerX: number, centerY: number, radiusX: number, radiusY: number) =>
      items.map((node, index) => {
        const angle = items.length <= 1 ? -Math.PI / 2 : (2 * Math.PI * index) / items.length - Math.PI / 2;
        return {
          ...node,
          x: centerX + Math.cos(angle) * radiusX,
          y: centerY + Math.sin(angle) * radiusY,
        };
      });
    return [...place(papers, 30, 50, 18, 34), ...place(concepts, 72, 50, 20, 34)];
  }, [graph.nodes]);
  const layoutMap = useMemo(() => new Map(layoutNodes.map((node) => [node.id, node])), [layoutNodes]);

  const visibleEdges = useMemo(() => {
    if (!selectedId) return graph.edges;
    return graph.edges.filter((edge) => edge.source === selectedId || edge.target === selectedId);
  }, [graph.edges, selectedId]);

  const edgeRows = selectedId ? selectedEdges : graph.edges;
  const visibleNodes = layoutNodes.filter((node) => filter === 'all' || node.type === filter);

  const openNode = (node: GraphNode) => {
    if (node.type === 'paper') onOpenPaper(node.id);
    else onOpenConcept(node.id);
  };

  if (error) return <div className="page"><div className="error">{error}</div></div>;

  return (
    <div className="page graph-page">
      <div className="row-between graph-header">
        <div>
          <h1>关系图</h1>
          <p className="muted">点击节点查看相邻关系，双击或点“打开详情”进入论文/概念页面。</p>
        </div>
        <div className="actions">
          <button className={filter === 'all' ? '' : 'ghost'} onClick={() => setFilter('all')}>全部</button>
          <button className={filter === 'paper' ? '' : 'ghost'} onClick={() => setFilter('paper')}>只看论文</button>
          <button className={filter === 'concept' ? '' : 'ghost'} onClick={() => setFilter('concept')}>只看概念</button>
        </div>
      </div>

      <div className="graph-workspace">
        <section className="graph card" onClick={() => setSelectedId(null)}>
          <svg className="graph-lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            {visibleEdges.map((edge) => {
              const source = layoutMap.get(edge.source);
              const target = layoutMap.get(edge.target);
              if (!source || !target) return null;
              const active = !selectedId || edge.source === selectedId || edge.target === selectedId;
              return (
                <line
                  key={edge.id}
                  x1={source.x}
                  y1={source.y}
                  x2={target.x}
                  y2={target.y}
                  className={active ? 'graph-edge active' : 'graph-edge'}
                  strokeWidth={Math.max(0.6, Math.min(2.2, edge.weight / 2))}
                />
              );
            })}
          </svg>

          <div className="graph-column-label paper">论文</div>
          <div className="graph-column-label concept">概念</div>

          {visibleNodes.map((node) => {
            const isSelected = node.id === selectedId;
            const isRelated = !selectedId || relatedIds.has(node.id);
            const degree = node.degree ?? graph.edges.filter((edge) => edge.source === node.id || edge.target === node.id).length;
            return (
              <button
                key={node.id}
                className={`graph-node ${node.type} ${node.shared ? 'shared' : ''} ${isSelected ? 'selected' : ''} ${isRelated ? '' : 'dimmed'}`}
                style={{ left: `${node.x}%`, top: `${node.y}%` }}
                title={node.label}
                onClick={(event) => {
                  event.stopPropagation();
                  setSelectedId(node.id);
                }}
                onDoubleClick={(event) => {
                  event.stopPropagation();
                  openNode(node);
                }}
              >
                <span className="node-title">{node.label}</span>
                <span className="node-meta">{node.type === 'paper' ? '论文' : node.shared ? '共享概念' : '概念'} · {degree} 条关系</span>
              </button>
            );
          })}

          {graph.nodes.length === 0 && <div className="empty-graph">暂无图谱数据，先导入或生成一篇论文。</div>}
        </section>

        <aside className="card graph-inspector">
          {selectedNode ? (
            <>
              <span className={`badge ${selectedNode.type}`}>{selectedNode.type === 'paper' ? '论文' : '概念'}</span>
              <h2>{selectedNode.label}</h2>
              {selectedNode.meta && <p className="muted">{selectedNode.meta}</p>}
              {selectedNode.aliases && <p className="muted">别名：{selectedNode.aliases.split('|').join('、')}</p>}
              {selectedNode.shared && <p className="shared-hint">这是共享概念，说明它同时连接了多篇论文。</p>}
              <p>已选中节点有 <b>{selectedEdges.length}</b> 条直接关系。</p>
              <button onClick={() => openNode(selectedNode)}>{selectedNode.type === 'paper' ? <FileText size={16} /> : <Brain size={16} />} 打开详情</button>
              <button className="ghost" onClick={() => setSelectedId(null)}>显示全部关系</button>
            </>
          ) : (
            <>
              <span className="badge">总览</span>
              <h2>图谱概览</h2>
              <p>共 <b>{graph.nodes.filter((node) => node.type === 'paper').length}</b> 篇论文，<b>{graph.nodes.filter((node) => node.type === 'concept').length}</b> 个概念，<b>{graph.edges.length}</b> 条关系。</p>
              <p className="muted">点击任意节点可以只看它的相邻论文和概念。</p>
            </>
          )}
        </aside>
      </div>

      <section className="card graph-relations">
        <div className="row-between">
          <h2>{selectedNode ? `与「${selectedNode.label}」相关的关系边` : '全部关系边'}</h2>
          <span className="badge">{edgeRows.length} 条</span>
        </div>
        {edgeRows.length === 0 && <p className="muted">暂无关系边。</p>}
        <div className="relation-list">
          {edgeRows.map((edge) => (
            <div className="relation-row" key={edge.id}>
              <button className={`relation-node ${edge.source_type}`} onClick={() => edge.source_type === 'paper' ? onOpenPaper(edge.source) : onOpenConcept(edge.source)}>
                {edge.source_label}
              </button>
              <span className="relation-mid">-- {edge.relation} / 权重 {edge.weight.toFixed(1)} --&gt;</span>
              <button className={`relation-node ${edge.target_type}`} onClick={() => edge.target_type === 'paper' ? onOpenPaper(edge.target) : onOpenConcept(edge.target)}>
                {edge.target_label}
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
