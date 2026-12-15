import { useEffect, useState, type FormEvent } from 'react';
import { Activity, ArrowDownRight, ArrowUpRight, BarChart3, BookOpen, Check, ChevronDown, CircleHelp, FileText, Globe2, LayoutDashboard, Newspaper, Plus, RefreshCw, Rss, Search, Settings2, ShieldAlert, Sparkles, Trash2, TrendingUp, Users, Waves, X } from 'lucide-react';

type Source = { id:number; name:string; feed_url:string; publisher:string|null; language:string; category:string|null; enabled:boolean; polling_interval_minutes:number; last_fetched_at:string|null; last_success_at:string|null; last_error:string|null; created_at:string };
type Article = { id:number; title:string; url:string; summary:string|null; published_at:string|null; author:string|null };
const nav = [
  { label: 'Dashboard', icon: LayoutDashboard, subs: ['Overview', 'Pipeline activity'] },
  { label: 'Sources', icon: Rss, subs: ['All sources', 'Feed health', 'Filtering rules'] },
  { label: 'Conflicts', icon: ShieldAlert, subs: ['All conflicts', 'Candidate groups', 'Attention discrepancy', 'Underreported'] },
  { label: 'Research', icon: Globe2, subs: ['Research queue', 'Statistics', 'Historical context'] },
  { label: 'Editorial', icon: FileText, subs: ['Review queue', 'Assessments', 'Instructions'] },
  { label: 'Publications', icon: Newspaper, subs: ['Articles', 'Daily editions', 'Weekly editions'] },
];

function SourceManager({tab}:{tab:string}) {
  const [sources,setSources] = useState<Source[]>([]);
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState('');
  const [showForm,setShowForm] = useState(false);
  const [busy,setBusy] = useState<number|null>(null);
  const [articles,setArticles] = useState<Record<number,Article[]>>({});
  const [form,setForm] = useState({name:'',feed_url:'',publisher:'',language:'en',category:'',polling_interval_minutes:30});
  const load = async () => { setLoading(true); try { const r=await fetch('/api/sources'); if(!r.ok) throw new Error('Could not load sources'); setSources(await r.json()); setError(''); } catch(e) { setError(e instanceof Error?e.message:'Request failed'); } finally { setLoading(false); } };
  useEffect(()=>{ void load(); },[]);
  const create = async (e:FormEvent) => { e.preventDefault(); setBusy(-1); try { const r=await fetch('/api/sources',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(form)}); const data=await r.json(); if(!r.ok) throw new Error(data.detail||'Could not add source'); setForm({name:'',feed_url:'',publisher:'',language:'en',category:'',polling_interval_minutes:30}); setShowForm(false); await load(); } catch(e) { setError(e instanceof Error?e.message:'Request failed'); } finally { setBusy(null); } };
  const refresh = async (id:number) => { setBusy(id); try { const r=await fetch('/api/sources/'+id+'/refresh',{method:'POST'}); const data=await r.json(); if(!r.ok) throw new Error(data.detail||'Refresh failed'); if(data.status==='error') throw new Error(data.message||'Feed refresh failed'); await load(); } catch(e) { setError(e instanceof Error?e.message:'Refresh failed'); await load(); } finally { setBusy(null); } };
  const toggle = async (s:Source) => { setBusy(s.id); try { const r=await fetch('/api/sources/'+s.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled:!s.enabled})}); if(!r.ok) throw new Error('Could not update source'); await load(); } catch(e) { setError(e instanceof Error?e.message:'Update failed'); } finally { setBusy(null); } };
  const remove = async (s:Source) => { if(!window.confirm('Delete '+s.name+' and its stored feed articles?')) return; setBusy(s.id); try { const r=await fetch('/api/sources/'+s.id,{method:'DELETE'}); if(!r.ok) throw new Error('Could not delete source'); await load(); } catch(e) { setError(e instanceof Error?e.message:'Delete failed'); } finally { setBusy(null); } };
  const showArticles = async (id:number) => { if(articles[id]) { setArticles(old=>{const copy={...old};delete copy[id];return copy;}); return; } try { const r=await fetch('/api/sources/'+id+'/articles?limit=8'); if(!r.ok) throw new Error('Could not load articles'); const data:Article[]=await r.json(); setArticles(old=>({...old,[id]:data})); } catch(e) { setError(e instanceof Error?e.message:'Request failed'); } };
  const visible = sources;
  return <section className="content source-page">
    <div className="heading"><div><div className="eyebrow">MONITORING <span>•</span> RSS INGESTION</div><h1>{tab==='Feed health'?'Feed health':'News sources'}</h1><p>{tab==='Feed health'?'Monitor polling, successful fetches and source errors.':'Connect trusted reporting sources. Articles are retained with their original attribution and links.'}</p></div><button className="primary-action" onClick={()=>setShowForm(v=>!v)}><Plus size={15}/>{showForm?'Close form':'Add source'}</button></div>
    {showForm&&<form className="source-form" onSubmit={create}><div className="form-title"><b>Connect an RSS or Atom feed</b><button type="button" onClick={()=>setShowForm(false)}><X size={16}/></button></div><div className="form-grid"><label>Source name<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})} placeholder="e.g. Reuters World"/></label><label>Feed URL<input required type="url" value={form.feed_url} onChange={e=>setForm({...form,feed_url:e.target.value})} placeholder="https://example.com/rss.xml"/></label><label>Publisher<input value={form.publisher} onChange={e=>setForm({...form,publisher:e.target.value})} placeholder="Publisher / outlet"/></label><label>Category<input value={form.category} onChange={e=>setForm({...form,category:e.target.value})} placeholder="World, politics, business..."/></label><label>Language<input value={form.language} onChange={e=>setForm({...form,language:e.target.value})} maxLength={12}/></label><label>Polling interval<select value={form.polling_interval_minutes} onChange={e=>setForm({...form,polling_interval_minutes:Number(e.target.value)})}><option value={5}>Every 5 minutes</option><option value={15}>Every 15 minutes</option><option value={30}>Every 30 minutes</option><option value={60}>Every hour</option><option value={180}>Every 3 hours</option><option value={360}>Every 6 hours</option><option value={720}>Every 12 hours</option><option value={1440}>Daily</option></select></label></div><div className="form-actions"><span>Only public HTTP(S) feed URLs are accepted.</span><button className="primary-action" disabled={busy===-1}>{busy===-1?'Adding…':'Save source'}</button></div></form>}
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
    <div className="source-summary"><div><strong>{sources.length}</strong><span>Configured sources</span></div><div><strong>{sources.filter(s=>s.enabled).length}</strong><span>Enabled</span></div><div><strong>{sources.filter(s=>s.last_error).length}</strong><span>With errors</span></div><div><strong>30s</strong><span>Worker check interval</span></div></div>
    <div className="panel source-table-panel"><div className="panel-head"><div><h3>{tab==='Feed health'?'Source status':'Configured feeds'}</h3><p>Automatic polling checks due feeds every 30 seconds.</p></div><button onClick={()=>void load()}><RefreshCw size={13}/> Refresh list</button></div>
    {loading?<div className="source-empty">Loading sources…</div>:visible.length===0?<div className="source-empty"><Rss size={25}/><b>No feeds connected yet</b><span>Add an RSS or Atom feed to start collecting original reporting.</span></div>:<div className="source-table-wrap"><table className="source-table"><thead><tr><th>Source</th><th>Status</th><th>Polling</th><th>Last successful fetch</th><th>Health</th><th>Actions</th></tr></thead><tbody>{visible.map(s=><><tr key={s.id}><td><b>{s.name}</b><small>{s.publisher||s.category||s.feed_url}</small></td><td><span className={s.enabled?'status-pill enabled':'status-pill paused'}>{s.enabled?'Enabled':'Paused'}</span></td><td>Every {s.polling_interval_minutes} min</td><td>{s.last_success_at?new Date(s.last_success_at).toLocaleString():'Never'}</td><td>{s.last_error?<span className="health-error" title={s.last_error}>Error</span>:s.last_success_at?<span className="health-ok"><Check size={12}/> Healthy</span>:<span className="health-pending">Awaiting first poll</span>}</td><td><div className="row-actions"><button title="Refresh now" disabled={busy===s.id||!s.enabled} onClick={()=>void refresh(s.id)}><RefreshCw size={14}/></button><button title={s.enabled?'Pause':'Enable'} disabled={busy===s.id} onClick={()=>void toggle(s)}>{s.enabled?'Pause':'Enable'}</button><button title="Show recent articles" onClick={()=>void showArticles(s.id)}>Articles</button><button title="Delete source" disabled={busy===s.id} onClick={()=>void remove(s)}><Trash2 size={14}/></button></div></td></tr>{articles[s.id]&&<tr key={s.id+'-articles'}><td colSpan={6}><div className="article-list">{articles[s.id].length?articles[s.id].map(a=><div key={a.id}><a href={a.url} target="_blank" rel="noreferrer">{a.title}</a><small>{a.published_at?new Date(a.published_at).toLocaleString():'Publication date unavailable'} · Original source</small></div>):<span>No articles collected from this feed yet.</span>}</div></td></tr>}</>)}</tbody></table></div>}
    </div>
    <div className="source-footnote"><ShieldAlert size={15}/> Feed collection stores article metadata and summaries; original reporting remains at the publisher's link. Automatic polling runs in a separate worker container.</div>
  </section>;
}


type FilterRule = {id:number;name:string;scope:'global'|'source';source_id:number|null;action:'include'|'exclude';match_type:'keyword'|'phrase';field:'title'|'summary'|'both';value:string;enabled:boolean};
function FilteringRules() {
  const [rules,setRules]=useState<FilterRule[]>([]);
  const [sources,setSources]=useState<Source[]>([]);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const [editing,setEditing]=useState<number|null>(null);
  const empty={name:'',scope:'global' as 'global'|'source',source_id:'',action:'include' as 'include'|'exclude',match_type:'keyword' as 'keyword'|'phrase',field:'both' as 'title'|'summary'|'both',value:'',enabled:true};
  const [form,setForm]=useState(empty);
  const load=async()=>{setLoading(true);try{const [rr,sr]=await Promise.all([fetch('/api/filtering-rules'),fetch('/api/sources')]);if(!rr.ok||!sr.ok)throw new Error('Could not load filtering rules');setRules(await rr.json());setSources(await sr.json());setError('');}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setLoading(false);}};
  useEffect(()=>{void load();},[]);
  const save=async(e:FormEvent)=>{e.preventDefault();setBusy(true);try{const payload={...form,source_id:form.scope==='source'?Number(form.source_id):null};const url=editing?'/api/filtering-rules/'+editing:'/api/filtering-rules';const r=await fetch(url,{method:editing?'PATCH':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not save rule');setForm(empty);setEditing(null);await load();}catch(e){setError(e instanceof Error?e.message:'Save failed');}finally{setBusy(false);}};
  const edit=(r:FilterRule)=>{setEditing(r.id);setForm({name:r.name,scope:r.scope,source_id:r.source_id?String(r.source_id):'',action:r.action,match_type:r.match_type,field:r.field,value:r.value,enabled:r.enabled});};
  const remove=async(id:number)=>{if(!window.confirm('Delete this filtering rule?'))return;setBusy(true);try{const r=await fetch('/api/filtering-rules/'+id,{method:'DELETE'});if(!r.ok)throw new Error('Could not delete rule');await load();}catch(e){setError(e instanceof Error?e.message:'Delete failed');}finally{setBusy(false);}};
  const toggle=async(r:FilterRule)=>{setBusy(true);try{const response=await fetch('/api/filtering-rules/'+r.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled:!r.enabled})});if(!response.ok)throw new Error('Could not update rule');await load();}catch(e){setError(e instanceof Error?e.message:'Update failed');}finally{setBusy(false);}};
  const reevaluate=async()=>{setBusy(true);try{const r=await fetch('/api/filtering-rules/reevaluate',{method:'POST'});if(!r.ok)throw new Error('Could not re-evaluate stored articles');await load();}catch(e){setError(e instanceof Error?e.message:'Re-evaluation failed');}finally{setBusy(false);}};
  return <section className="content source-page">
    <div className="heading"><div><div className="eyebrow">MONITORING <span>•</span> ARTICLE TRIAGE</div><h1>Filtering rules</h1><p>Guide what gets surfaced without throwing away articles that may matter to a wider conflict.</p></div><button className="primary-action" onClick={()=>{setEditing(null);setForm(empty);}}>New rule</button></div>
    <div className="filter-guidance"><b>How filtering works</b><span>Exclude matches always take precedence. Include matches mark an article as relevant. If include rules exist but none match, the article stays in review — it is never deleted. Every decision is stored with its reason.</span></div>
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
    <form className="source-form" onSubmit={save}>
      <div className="form-title"><b>{editing?'Edit filtering rule':'Create a filtering rule'}</b>{editing&&<button type="button" onClick={()=>{setEditing(null);setForm(empty);}}>Cancel edit</button>}</div>
      <div className="form-grid filter-form-grid">
        <label>Rule name<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})} placeholder="e.g. Armed conflict coverage"/></label>
        <label>Rule type<select value={form.action} onChange={e=>setForm({...form,action:e.target.value as 'include'|'exclude'})}><option value="include">Include / required</option><option value="exclude">Exclude</option></select></label>
        <label>Match<input required value={form.value} onChange={e=>setForm({...form,value:e.target.value})} placeholder="e.g. ceasefire"/></label>
        <label>Match style<select value={form.match_type} onChange={e=>setForm({...form,match_type:e.target.value as 'keyword'|'phrase'})}><option value="keyword">Whole keyword</option><option value="phrase">Exact phrase</option></select></label>
        <label>Look in<select value={form.field} onChange={e=>setForm({...form,field:e.target.value as 'title'|'summary'|'both'})}><option value="both">Title and summary</option><option value="title">Title only</option><option value="summary">Summary only</option></select></label>
        <label>Applies to<select value={form.scope} onChange={e=>setForm({...form,scope:e.target.value as 'global'|'source',source_id:e.target.value==='global'?'':form.source_id})}><option value="global">All sources (global)</option><option value="source">One source only</option></select></label>
        {form.scope==='source'&&<label>Source<select required value={form.source_id} onChange={e=>setForm({...form,source_id:e.target.value})}><option value="">Choose a source</option>{sources.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>}
      </div>
      <div className="form-actions"><span>Rules are re-applied to stored articles when saved.</span><button className="primary-action" disabled={busy|| (form.scope==='source'&&!form.source_id)}>{busy?'Saving…':editing?'Save changes':'Add rule'}</button></div>
    </form>
    <div className="panel source-table-panel"><div className="panel-head"><div><h3>Configured rules</h3><p>{rules.length} rules · global and source-specific</p></div><button onClick={()=>void reevaluate()} disabled={busy}>Re-evaluate stored articles</button></div>
    {loading?<div className="source-empty">Loading rules…</div>:rules.length===0?<div className="source-empty"><b>No filtering rules yet</b><span>Without rules, all collected articles are retained as included.</span></div>:<div className="rule-list">{rules.map(r=><div className="rule-row" key={r.id}><div className="rule-type"><span className={r.action==='include'?'rule-include':'rule-exclude'}>{r.action==='include'?'INCLUDE':'EXCLUDE'}</span><span className="rule-scope">{r.scope==='global'?'Global':sources.find(s=>s.id===r.source_id)?.name||'Source'}</span></div><div className="rule-description"><b>{r.name}</b><span><strong>{r.value}</strong> · {r.match_type} · {r.field}</span></div><span className={r.enabled?'rule-enabled':'rule-disabled'}>{r.enabled?'Enabled':'Paused'}</span><div className="row-actions"><button disabled={busy} onClick={()=>edit(r)}>Edit</button><button disabled={busy} onClick={()=>void toggle(r)}>{r.enabled?'Pause':'Enable'}</button><button disabled={busy} onClick={()=>void remove(r.id)}>Delete</button></div></div>)}</div>}
    </div>
  </section>;
}


type ConflictArticleView = {id:number;title:string;url:string;summary:string|null;published_at:string|null;source_id:number;source_name:string;match_method:string;match_score:number|null};
type TrackedConflict = {id:number;title:string;description:string|null;status:'active'|'review'|'closed';created_at:string;updated_at:string;article_count:number;source_count:number;articles:ConflictArticleView[]};
type CoverageRow = {conflict_id:number;title:string;status:string;window_days:number;article_count:number;source_count:number;undated_article_count:number;daily:{date:string;article_count:number}[];sources:{source_id:number;source_name:string;article_count:number}[]};
type CoverageSummary = {window_days:number;total_article_count:number;total_source_count:number;conflict_count:number;conflicts:CoverageRow[]};
type CandidateGroup = {lead_title:string;article_count:number;confidence:number;matching_terms:string[];articles:{id:number;title:string;url:string;summary:string|null;published_at:string|null;source_id:number;source_name:string}[]};
function ConflictWorkspace({tab}:{tab:string}) {
  const [conflicts,setConflicts]=useState<TrackedConflict[]>([]);
  const [groups,setGroups]=useState<CandidateGroup[]>([]);
  const [coverage,setCoverage]=useState<CoverageSummary|null>(null);
  const [coverageDays,setCoverageDays]=useState(30);
  const [coverageLoading,setCoverageLoading]=useState(false);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState<number|null>(null);
  const [error,setError]=useState('');
  const [titles,setTitles]=useState<Record<number,string>>({});
  const [descriptions,setDescriptions]=useState<Record<number,string>>({});
  const load=async()=>{setLoading(true);try{const [cr,gr]=await Promise.all([fetch('/api/conflicts'),fetch('/api/conflicts/candidates')]);if(!cr.ok||!gr.ok)throw new Error('Could not load conflict data');setConflicts(await cr.json());const gd=await gr.json();setGroups(gd.groups||[]);setError('');}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setLoading(false);}};
  useEffect(()=>{void load();},[]);
  const loadCoverage=async()=>{setCoverageLoading(true);try{const r=await fetch('/api/conflicts/coverage/summary?days='+coverageDays);if(!r.ok)throw new Error('Could not load coverage data');setCoverage(await r.json());}catch(e){setError(e instanceof Error?e.message:'Coverage request failed');}finally{setCoverageLoading(false);}};
  useEffect(()=>{if(tab==='Attention discrepancy'||tab==='Underreported')void loadCoverage();},[tab,coverageDays]);
  const create=async(group:CandidateGroup,index:number)=>{setBusy(index);try{const r=await fetch('/api/conflicts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:(titles[index]||group.lead_title).trim(),description:descriptions[index]||'',article_ids:group.articles.map(a=>a.id)})});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not create conflict');await load();}catch(e){setError(e instanceof Error?e.message:'Create failed');}finally{setBusy(null);}};
  const setStatus=async(id:number,status:string)=>{setBusy(id);try{const r=await fetch('/api/conflicts/'+id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status})});if(!r.ok)throw new Error('Could not update conflict');await load();}catch(e){setError(e instanceof Error?e.message:'Update failed');}finally{setBusy(null);}};
  const candidatesTab=tab==='Candidate groups';
  const coverageTab=tab==='Attention discrepancy'||tab==='Underreported';
  if(coverageTab){
    const rows=[...(coverage?.conflicts||[])].sort((a,b)=>tab==='Underreported'?(a.article_count-b.article_count):(b.article_count-a.article_count));
    const maxDaily=Math.max(1,...rows.flatMap(row=>row.daily.map(day=>day.article_count)));
    return <section className="content source-page conflict-page">
      <div className="heading"><div><div className="eyebrow">MONITORING <span>•</span> MEDIA ATTENTION</div><h1>{tab}</h1><p>{tab==='Attention discrepancy'?'Compare how much monitored coverage each tracked conflict receives.':'Find conflicts receiving relatively little coverage in the configured feeds.'}</p></div><button className="primary-action" onClick={()=>void loadCoverage()}><RefreshCw size={14}/> Refresh coverage</button></div>
      <div className="coverage-controls">Measurement window <select value={coverageDays} onChange={e=>setCoverageDays(Number(e.target.value))}><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option><option value={365}>Last 365 days</option></select><span>Publication dates · UTC</span></div>
      {coverageLoading&&!coverage?<div className="panel source-empty">Calculating monitored coverage…</div>:coverage&&<>
        <div className="coverage-summary"><div><strong>{coverage.total_article_count}</strong><span>Articles in window</span></div><div><strong>{coverage.total_source_count}</strong><span>Distinct outlets represented</span></div><div><strong>{coverage.conflict_count}</strong><span>Tracked conflicts</span></div></div>
        <div className="panel source-table-panel"><div className="panel-head"><div><h3>{tab==='Attention discrepancy'?'Coverage by conflict':'Lowest monitored coverage'}</h3><p>Articles and distinct outlets in the selected window</p></div></div>
          {rows.length===0?<div className="source-empty"><b>No tracked conflicts yet</b><span>Confirm candidate groups to start measuring their coverage.</span></div>:rows.map(row=><div className="coverage-row" key={row.conflict_id}>
            <div><h4>{row.title}</h4><small>#{row.conflict_id} · {row.status}{row.undated_article_count?' · '+row.undated_article_count+' undated articles excluded from trend':''}</small><div className="coverage-source-list">{row.sources.map(source=><span key={source.source_id}>{source.source_name} · {source.article_count}</span>)}</div></div>
            <div className="coverage-number">{row.article_count}<small> articles</small></div><div className="coverage-number">{row.source_count}<small> outlets</small></div>
            <div className="coverage-bars" title="Daily article counts">{row.daily.map(day=><i key={day.date} title={day.date+': '+day.article_count+' articles'} style={{height:Math.max(day.article_count?3:0,day.article_count/maxDaily*30)+'px'}}/>)}</div>
          </div>)}
        </div>
        <p className="coverage-note">Coverage measures only the articles collected from your configured feeds. It is not a measure of real-world importance or newsworthiness. “Underreported” here means low observed coverage in this feed set—not a conclusion that a story deserves more attention. Undated articles are reported separately and excluded from the time trend.</p>
      </>}
    </section>;
  }
  return <section className="content source-page conflict-page">
    <div className="heading"><div><div className="eyebrow">MONITORING <span>•</span> CONFLICT INTELLIGENCE</div><h1>{candidatesTab?'Candidate groups':'Tracked conflicts'}</h1><p>{candidatesTab?'Review article clusters that may describe the same underlying dispute. Nothing is merged without editorial confirmation.':'Follow disputes across publications, with every linked article retaining its original source and URL.'}</p></div><button className="primary-action" onClick={()=>void load()}><RefreshCw size={14}/> Refresh analysis</button></div>
    <div className="filter-guidance conflict-guidance"><b>Review-first matching</b><span>Groups are provisional suggestions based on shared topic terms in article titles and summaries. Matching terms and a similarity score are shown as evidence. Confirm, rename and describe each conflict before it enters the tracker.</span></div>
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
    {loading?<div className="panel source-empty">Analysing collected articles…</div>:candidatesTab?<div className="candidate-list">
      <div className="panel-head candidate-summary"><div><h3>{groups.length} candidate groups</h3><p>Unassigned articles considered · excluded articles are omitted</p></div><span className="period">EDITOR REVIEW REQUIRED</span></div>
      {groups.length===0?<div className="panel source-empty"><b>No candidate groups found</b><span>Collect more articles from multiple sources or broaden feed coverage. Articles are not automatically merged.</span></div>:groups.map((group,index)=><div className="panel candidate-card" key={group.articles.map(a=>a.id).join('-')}>
        <div className="candidate-head"><div><span className="candidate-label">POTENTIAL SHARED DISPUTE</span><h3>{group.article_count} related articles</h3></div><span className="candidate-score">{Math.round(group.confidence*100)}% term similarity</span></div>
        <div className="matching-terms"><span>Shared terms</span>{group.matching_terms.map(term=><b key={term}>{term}</b>)}</div>
        <div className="candidate-articles">{group.articles.map(article=><div className="candidate-article" key={article.id}><div><a href={article.url} target="_blank" rel="noreferrer">{article.title}</a><small>{article.source_name} · {article.published_at?new Date(article.published_at).toLocaleDateString():'Date unavailable'}</small></div></div>)}</div>
        <div className="candidate-create"><label>Conflict title<input value={titles[index]??group.lead_title} onChange={e=>setTitles(old=>({...old,[index]:e.target.value}))}/></label><label>Context / description<textarea rows={2} value={descriptions[index]||''} onChange={e=>setDescriptions(old=>({...old,[index]:e.target.value}))} placeholder="What is the underlying dispute? Add a short neutral description."/></label><div className="form-actions"><span>All {group.article_count} articles will be linked; you can refine the group later.</span><button className="primary-action" disabled={busy!==null||!(titles[index]??group.lead_title).trim()} onClick={()=>void create(group,index)}>{busy===index?'Creating…':'Confirm and track conflict'}</button></div></div>
      </div>)}
    </div>:<div className="conflict-list">
      <div className="panel-head"><div><h3>{conflicts.length} tracked conflicts</h3><p>Each article belongs to at most one tracked conflict.</p></div><button onClick={()=>void load()}><RefreshCw size={13}/> Refresh</button></div>
      {conflicts.length===0?<div className="panel source-empty"><b>No conflicts tracked yet</b><span>Review Candidate groups to confirm the first shared disputes.</span></div>:conflicts.map(conflict=><div className="panel tracked-conflict" key={conflict.id}>
        <div className="tracked-head"><div><span className="candidate-label">CONFLICT #{conflict.id}</span><h3>{conflict.title}</h3>{conflict.description&&<p>{conflict.description}</p>}</div><select value={conflict.status} disabled={busy===conflict.id} onChange={e=>void setStatus(conflict.id,e.target.value)}><option value="active">Active</option><option value="review">Under review</option><option value="closed">Closed</option></select></div>
        <div className="tracked-stats"><span><b>{conflict.article_count}</b> articles</span><span><b>{conflict.source_count}</b> sources</span><span>Updated {new Date(conflict.updated_at).toLocaleDateString()}</span></div>
        <div className="candidate-articles">{conflict.articles.map(article=><div className="candidate-article" key={article.id}><div><a href={article.url} target="_blank" rel="noreferrer">{article.title}</a><small>{article.source_name} · {article.published_at?new Date(article.published_at).toLocaleDateString():'Date unavailable'}</small></div></div>)}</div>
      </div>)}
    </div>}
  </section>;
}


type ResearchConflict = {id:number;title:string;description:string|null};
type ResearchProfile = {conflict_id:number;overview:string|null;history:string|null;geographic_context:string|null;social_context:string|null;affected_population:string|null;open_questions:string|null;research_status:string;updated_at:string|null};
type ResearchParty = {id:number;name:string;party_type:string;role:string|null;position:string|null;interests:string|null;resources_and_constraints:string|null};
type ResearchEvidence = {id:number;category:string;claim:string;source_title:string;source_url:string;publisher:string|null;reliability:number;limitations:string|null;published_at:string|null};
type ResearchAssessment = {id:number;impact:number;scale:number;severity:number;duration:number;proximity:number;public_interest:number;evidence_quality:number;score:number;rationale:string;assessed_at:string};
const emptyProfile=(id:number):ResearchProfile=>({conflict_id:id,overview:'',history:'',geographic_context:'',social_context:'',affected_population:'',open_questions:'',research_status:'in_progress',updated_at:null});
function ResearchWorkspace(){
  const [conflicts,setConflicts]=useState<ResearchConflict[]>([]);
  const [selected,setSelected]=useState<number>(0);
  const [profile,setProfile]=useState<ResearchProfile>(emptyProfile(0));
  const [parties,setParties]=useState<ResearchParty[]>([]);
  const [evidence,setEvidence]=useState<ResearchEvidence[]>([]);
  const [assessments,setAssessments]=useState<ResearchAssessment[]>([]);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [partyForm,setPartyForm]=useState({name:'',party_type:'organisation',role:'',position:'',interests:'',resources_and_constraints:''});
  const [evidenceForm,setEvidenceForm]=useState({category:'background',claim:'',source_title:'',source_url:'',publisher:'',reliability:3,limitations:''});
  const [assessmentForm,setAssessmentForm]=useState({impact:3,scale:3,severity:3,duration:3,proximity:3,public_interest:3,evidence_quality:3,rationale:''});
  const loadConflicts=async()=>{try{const r=await fetch('/api/conflicts');if(!r.ok)throw new Error('Could not load tracked conflicts');const rows=await r.json();setConflicts(rows);if(rows.length&&!selected)setSelected(rows[0].id);}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setLoading(false);}};
  useEffect(()=>{void loadConflicts();},[]);
  const loadResearch=async(id:number)=>{setLoading(true);try{const r=await fetch('/api/conflicts/'+id+'/research');if(!r.ok)throw new Error('Could not load research');const data=await r.json();setProfile(data.profile);setParties(data.parties);setEvidence(data.evidence);setAssessments(data.assessments);setError('');}catch(e){setError(e instanceof Error?e.message:'Research request failed');}finally{setLoading(false);}};
  useEffect(()=>{if(selected)void loadResearch(selected);},[selected]);
  const saveProfile=async(e:FormEvent)=>{e.preventDefault();setBusy(true);try{const r=await fetch('/api/conflicts/'+selected+'/research',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(profile)});if(!r.ok)throw new Error('Could not save research profile');setProfile(await r.json());setError('');}catch(e){setError(e instanceof Error?e.message:'Save failed');}finally{setBusy(false);}};
  const addParty=async(e:FormEvent)=>{e.preventDefault();setBusy(true);try{const r=await fetch('/api/conflicts/'+selected+'/parties',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(partyForm)});if(!r.ok)throw new Error('Could not add party');setPartyForm({name:'',party_type:'organisation',role:'',position:'',interests:'',resources_and_constraints:''});await loadResearch(selected);}catch(e){setError(e instanceof Error?e.message:'Add party failed');}finally{setBusy(false);}};
  const removeParty=async(id:number)=>{if(!window.confirm('Remove this party from the research record?'))return;const r=await fetch('/api/conflicts/'+selected+'/parties/'+id,{method:'DELETE'});if(r.ok)await loadResearch(selected);else setError('Could not remove party');};
  const addEvidence=async(e:FormEvent)=>{e.preventDefault();setBusy(true);try{const r=await fetch('/api/conflicts/'+selected+'/evidence',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(evidenceForm)});if(!r.ok)throw new Error('Could not add evidence record');setEvidenceForm({category:'background',claim:'',source_title:'',source_url:'',publisher:'',reliability:3,limitations:''});await loadResearch(selected);}catch(e){setError(e instanceof Error?e.message:'Add evidence failed');}finally{setBusy(false);}};
  const removeEvidence=async(id:number)=>{if(!window.confirm('Remove this evidence record?'))return;const r=await fetch('/api/conflicts/'+selected+'/evidence/'+id,{method:'DELETE'});if(r.ok)await loadResearch(selected);else setError('Could not remove evidence');};
  const addAssessment=async(e:FormEvent)=>{e.preventDefault();setBusy(true);try{const r=await fetch('/api/conflicts/'+selected+'/assessments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(assessmentForm)});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not save assessment');setAssessmentForm({...assessmentForm,rationale:''});await loadResearch(selected);}catch(e){setError(e instanceof Error?e.message:'Assessment failed');}finally{setBusy(false);}};
  const scoreOptions=[1,2,3,4,5].map(v=>({value:String(v),label:String(v)}));
  if(loading&&!conflicts.length)return <section className="content"><div className="panel source-empty">Loading research workspace…</div></section>;
  return <section className="content source-page research-page">
    <div className="heading"><div><div className="eyebrow">CONFLICT INTELLIGENCE <span>•</span> RESEARCH DESK</div><h1>Research & significance</h1><p>Build a sourced picture of each conflict before judging its public importance.</p></div><button className="primary-action" onClick={()=>selected&&void loadResearch(selected)}><RefreshCw size={14}/> Refresh research</button></div>
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
    <div className="research-select"><label>Tracked conflict<select value={selected||''} onChange={e=>setSelected(Number(e.target.value))}><option value="">Choose a conflict</option>{conflicts.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></label><span>Research notes, parties and assessments are stored against the selected conflict.</span></div>
    {!selected?<div className="panel source-empty"><b>No tracked conflicts yet</b><span>Confirm a candidate group in Conflicts before beginning research.</span></div>:<>
      <form className="panel research-panel" onSubmit={saveProfile}>
        <div className="panel-head"><div><h3>Conflict research profile</h3><p>Separate factual context from interpretation. Cite claims in the evidence register below.</p></div><select value={profile.research_status} onChange={e=>setProfile({...profile,research_status:e.target.value})}><option value="in_progress">In progress</option><option value="ready">Research ready</option><option value="not_started">Not started</option></select></div>
        <div className="research-fields">
          <label>Overview<textarea value={profile.overview||''} onChange={e=>setProfile({...profile,overview:e.target.value})} placeholder="What is happening, where and why? Distinguish confirmed facts from disputed claims."/></label>
          <label>Historical context<textarea value={profile.history||''} onChange={e=>setProfile({...profile,history:e.target.value})} placeholder="Origins, key turning points, prior agreements and relevant history."/></label>
          <label>Geographic context<textarea value={profile.geographic_context||''} onChange={e=>setProfile({...profile,geographic_context:e.target.value})} placeholder="Locations, borders, infrastructure, resources and local conditions."/></label>
          <label>Social context<textarea value={profile.social_context||''} onChange={e=>setProfile({...profile,social_context:e.target.value})} placeholder="Political, economic, cultural and community context."/></label>
          <label>Affected population<textarea value={profile.affected_population||''} onChange={e=>setProfile({...profile,affected_population:e.target.value})} placeholder="Who is affected, how many, and what is known or uncertain?"/></label>
          <label>Open questions<textarea value={profile.open_questions||''} onChange={e=>setProfile({...profile,open_questions:e.target.value})} placeholder="What remains unverified? What should researchers investigate next?"/></label>
        </div>
        <div className="research-actions"><span>{profile.updated_at?'Last saved '+new Date(profile.updated_at).toLocaleString():'Not saved yet'}</span><button className="primary-action" disabled={busy}>Save research profile</button></div>
      </form>
      <div className="research-grid">
        <div className="panel research-panel"><div className="panel-head"><div><h3>Parties & interests</h3><p>Map actors without assuming either side is internally unified.</p></div><span className="period">{parties.length} ACTORS</span></div>
          <form className="research-form" onSubmit={addParty}><label>Party / actor name<input required value={partyForm.name} onChange={e=>setPartyForm({...partyForm,name:e.target.value})} placeholder="Government, community, organisation…"/></label><label>Actor type<select value={partyForm.party_type} onChange={e=>setPartyForm({...partyForm,party_type:e.target.value})}><option value="state">State</option><option value="government">Government</option><option value="armed_group">Armed group</option><option value="organisation">Organisation</option><option value="community">Community</option><option value="individual">Individual</option><option value="other">Other</option></select></label>
          <label>Role<textarea value={partyForm.role} onChange={e=>setPartyForm({...partyForm,role:e.target.value})} placeholder="Role in the dispute"/></label><label>Stated position<textarea value={partyForm.position} onChange={e=>setPartyForm({...partyForm,position:e.target.value})} placeholder="What does this actor publicly seek?"/></label><label>Interests<textarea value={partyForm.interests} onChange={e=>setPartyForm({...partyForm,interests:e.target.value})} placeholder="Political, economic, security or other interests"/></label><label>Resources & constraints<textarea value={partyForm.resources_and_constraints} onChange={e=>setPartyForm({...partyForm,resources_and_constraints:e.target.value})} placeholder="Capabilities, dependencies and limits"/></label><button className="primary-action" disabled={busy}>Add actor</button></form>
          <div className="research-records">{parties.map(p=><article key={p.id}><div><b>{p.name}</b><small>{p.party_type.replace('_',' ')}{p.role?' · '+p.role:''}</small><p>{p.interests||p.position||'No interests recorded yet.'}</p></div><button onClick={()=>void removeParty(p.id)} title="Remove actor"><Trash2 size={14}/></button></article>)}{!parties.length&&<p className="research-empty">No actors recorded yet.</p>}</div>
        </div>
        <div className="panel research-panel"><div className="panel-head"><div><h3>Evidence register</h3><p>Keep source attribution, claims and limitations together.</p></div><span className="period">{evidence.length} SOURCES</span></div>
          <form className="research-form" onSubmit={addEvidence}><label>Claim supported<input required value={evidenceForm.claim} onChange={e=>setEvidenceForm({...evidenceForm,claim:e.target.value})} placeholder="Specific factual claim, not a vague topic"/></label><label>Source title<input required value={evidenceForm.source_title} onChange={e=>setEvidenceForm({...evidenceForm,source_title:e.target.value})} placeholder="Report, dataset or article title"/></label><label>Source URL<input required type="url" value={evidenceForm.source_url} onChange={e=>setEvidenceForm({...evidenceForm,source_url:e.target.value})} placeholder="https://…"/></label><label>Publisher<input value={evidenceForm.publisher} onChange={e=>setEvidenceForm({...evidenceForm,publisher:e.target.value})} placeholder="Publisher / institution"/></label><label>Evidence category<select value={evidenceForm.category} onChange={e=>setEvidenceForm({...evidenceForm,category:e.target.value})}><option value="background">Background</option><option value="statistics">Statistics</option><option value="human_impact">Human impact</option><option value="official">Official record</option><option value="academic">Academic research</option><option value="reporting">Journalism</option><option value="other">Other</option></select></label><label>Reliability (1–5)<select value={evidenceForm.reliability} onChange={e=>setEvidenceForm({...evidenceForm,reliability:Number(e.target.value)})}>{scoreOptions.map(o=><option key={o.value} value={o.value}>{o.label}</option>)}</select></label><label>Limitations / caveats<textarea value={evidenceForm.limitations} onChange={e=>setEvidenceForm({...evidenceForm,limitations:e.target.value})} placeholder="Methodology, bias, uncertainty, missing data…"/></label><button className="primary-action" disabled={busy}>Add evidence</button></form>
          <div className="research-records">{evidence.map(item=><article key={item.id}><div><b><a href={item.source_url} target="_blank" rel="noreferrer">{item.source_title}</a></b><small>{item.publisher||'Publisher not specified'} · {item.category.replace('_',' ')} · reliability {item.reliability}/5</small><p>{item.claim}</p>{item.limitations&&<small>Limitations: {item.limitations}</small>}</div><button onClick={()=>void removeEvidence(item.id)} title="Remove evidence"><Trash2 size={14}/></button></article>)}{!evidence.length&&<p className="research-empty">No evidence sources recorded yet.</p>}</div>
        </div>
      </div>
      <div className="panel research-panel assessment-panel"><div className="panel-head"><div><h3>Newsworthiness assessment</h3><p>Rate the real-world significance independently of how often the media reports it.</p></div>{assessments[0]&&<div className="assessment-score"><strong>{assessments[0].score}</strong><small>/ 100 · latest assessment</small></div>}</div>
        <form className="assessment-form" onSubmit={addAssessment}>
          {([['impact','Human / societal impact'],['scale','Scale of people or systems affected'],['severity','Severity of consequences'],['duration','Expected duration'],['proximity','Geographic / civic proximity'],['public_interest','Public interest'] ] as [keyof typeof assessmentForm,string][]).map(([key,label])=><label key={key}>{label}<select value={assessmentForm[key]} onChange={e=>setAssessmentForm({...assessmentForm,[key]:Number(e.target.value)})}>{scoreOptions.map(o=><option key={o.value} value={o.value}>{o.value} · {['Very low','Low','Moderate','High','Very high'][Number(o.value)-1]}</option>)}</select></label>)}
          <label>Evidence quality / confidence<select value={assessmentForm.evidence_quality} onChange={e=>setAssessmentForm({...assessmentForm,evidence_quality:Number(e.target.value)})}>{scoreOptions.map(o=><option key={o.value} value={o.value}>{o.value} · {['Very weak','Weak','Mixed','Strong','Very strong'][Number(o.value)-1]}</option>)}</select></label>
          <label className="assessment-rationale">Reasoning<textarea required minLength={10} value={assessmentForm.rationale} onChange={e=>setAssessmentForm({...assessmentForm,rationale:e.target.value})} placeholder="Explain the ratings, cite evidence IDs where useful, note uncertainty and what could change the assessment."/></label>
          <button className="primary-action" disabled={busy}>Save assessment snapshot</button>
        </form>
        <div className="assessment-history">{assessments.map(a=><article key={a.id}><div><b>{a.score}/100</b><small>{new Date(a.assessed_at).toLocaleString()} · confidence {a.evidence_quality}/5</small><p>{a.rationale}</p><small>Impact {a.impact} · scale {a.scale} · severity {a.severity} · duration {a.duration} · proximity {a.proximity} · public interest {a.public_interest}</small></div></article>)}{!assessments.length&&<p className="research-empty">No assessment snapshots yet. Complete research first, then record an explained assessment.</p>}</div>
        <p className="coverage-note">Score formula: impact 25%, scale 20%, severity 15%, duration 10%, proximity 10%, public interest 20%, mapped from 1–5 to 0–100. Evidence quality is stored separately as confidence and does not increase the score. Assessments are immutable snapshots; new assessments preserve the history.</p>
      </div>
    </>}
  </section>;
}


type EditorialBrief = {
  conflict_id:number; conflict_title:string; generated_at:string; research_status:string;
  coverage:{article_count:number;outlet_count:number;outlets:string[];window_days:number;undated_articles:number};
  newsworthiness:{score:number|null;assessed_at:string|null;evidence_confidence:number|null;interpretation:string;caveat:string};
  research_gaps:{area:string;task:string}[];
  evidence_gaps:{category:string;task:string}[];
  perspective_gaps:{actor:string|null;task:string}[];
  story_angles:{label:string;angle:string;why:string}[];
  evidence_register:{id:number;category:string;claim:string;source_title:string;source_url:string;publisher:string|null;reliability:number;limitations:string|null}[];
  editorial_cautions:string[];
};
function EditorialWorkspace() {
  const [conflicts,setConflicts]=useState<TrackedConflict[]>([]);
  const [selected,setSelected]=useState<number|''>('');
  const [days,setDays]=useState(30);
  const [brief,setBrief]=useState<EditorialBrief|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const loadConflicts=async()=>{
    setLoading(true);
    try {
      const r=await fetch('/api/conflicts');
      if(!r.ok) throw new Error('Could not load tracked conflicts');
      const data:TrackedConflict[]=await r.json();
      setConflicts(data);
      setSelected(current=>current&&data.some(c=>c.id===current)?current:(data[0]?.id??''));
      setError('');
    } catch(e) {setError(e instanceof Error?e.message:'Request failed');}
    finally {setLoading(false);}
  };
  useEffect(()=>{void loadConflicts();},[]);
  const loadBrief=async(id:number,windowDays=days)=>{
    setBusy(true);
    try {
      const r=await fetch('/api/conflicts/'+id+'/editorial-brief?days='+windowDays);
      const data=await r.json();
      if(!r.ok) throw new Error(data.detail||'Could not generate editorial brief');
      setBrief(data);setError('');
    } catch(e) {setBrief(null);setError(e instanceof Error?e.message:'Brief request failed');}
    finally {setBusy(false);}
  };
  useEffect(()=>{if(selected)void loadBrief(selected,days);else setBrief(null);},[selected,days]);
  const conflict=conflicts.find(c=>c.id===selected);
  return <section className="content source-page editorial-page">
    <div className="heading"><div><div className="eyebrow">EDITORIAL DESK <span>•</span> STORY DEVELOPMENT</div><h1>Editorial briefs</h1><p>Turn monitored coverage and verified research into useful reporting questions and story angles.</p></div><button className="primary-action" onClick={()=>selected&&void loadBrief(selected)} disabled={!selected||busy}><RefreshCw size={14}/>{busy?'Building…':'Refresh brief'}</button></div>
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
    <div className="editorial-toolbar">
      <label>Tracked conflict<select value={selected} onChange={e=>setSelected(e.target.value?Number(e.target.value):'')}><option value="">Choose a conflict</option>{conflicts.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></label>
      <label>Coverage window<select value={days} onChange={e=>setDays(Number(e.target.value))}><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option><option value={365}>Last 365 days</option></select></label>
      <span>{conflict?conflict.status.toUpperCase()+' · '+conflict.article_count+' linked articles':'Select a conflict to begin'}</span>
    </div>
    {loading?<div className="panel source-empty">Loading conflicts…</div>:!conflicts.length?<div className="panel source-empty"><FileText size={25}/><b>No tracked conflicts yet</b><span>Review candidate groups in Conflicts before creating an editorial brief.</span></div>:!brief?<div className="panel source-empty">{busy?'Building evidence-grounded brief…':'Choose a conflict to view its brief.'}</div>:<>
      <div className="editorial-scorecards">
        <div><small>MONITORED ARTICLES</small><strong>{brief.coverage.article_count}</strong><span>{brief.coverage.outlet_count} outlets · {brief.coverage.undated_articles} undated</span></div>
        <div><small>NEWSWORTHINESS</small><strong>{brief.newsworthiness.score===null?'—':brief.newsworthiness.score+'/100'}</strong><span>{brief.newsworthiness.evidence_confidence===null?'No confidence rating':'Evidence confidence '+brief.newsworthiness.evidence_confidence+'/5'}</span></div>
        <div><small>RESEARCH GAPS</small><strong>{brief.research_gaps.length+brief.evidence_gaps.length+brief.perspective_gaps.length}</strong><span>Context, evidence and perspectives to investigate</span></div>
      </div>
      <div className="panel editorial-attention"><div><span className="eyebrow">ATTENTION VS SIGNIFICANCE</span><p>{brief.newsworthiness.interpretation}</p><small>{brief.newsworthiness.caveat}</small></div><div className="editorial-outlets">{brief.coverage.outlets.length?brief.coverage.outlets.map(name=><span key={name}>{name}</span>):<span>No outlet data</span>}</div></div>
      <div className="editorial-columns">
        <div className="panel editorial-panel"><div className="panel-head"><div><h3>Research tasks</h3><p>Gaps are prompts for reporting, not assumed facts.</p></div><span className="period">{brief.research_gaps.length+brief.evidence_gaps.length+brief.perspective_gaps.length} OPEN</span></div>
          <div className="editorial-task-group"><b>Missing context</b>{brief.research_gaps.map((item,i)=><article key={'r'+i}><strong>{item.area.replaceAll('_',' ')}</strong><p>{item.task}</p></article>)}{!brief.research_gaps.length&&<p className="editorial-clear">Core context fields have been filled in.</p>}</div>
          <div className="editorial-task-group"><b>Evidence to find</b>{brief.evidence_gaps.map((item,i)=><article key={'e'+i}><strong>{item.category.replaceAll('_',' ')}</strong><p>{item.task}</p></article>)}{!brief.evidence_gaps.length&&<p className="editorial-clear">All suggested evidence categories are represented.</p>}</div>
          <div className="editorial-task-group"><b>Missing perspectives</b>{brief.perspective_gaps.map((item,i)=><article key={'p'+i}><strong>{item.actor||'Stakeholder mapping'}</strong><p>{item.task}</p></article>)}{!brief.perspective_gaps.length&&<p className="editorial-clear">Recorded actors have stated positions.</p>}</div>
        </div>
        <div className="panel editorial-panel"><div className="panel-head"><div><h3>Potential story angles</h3><p>Starting points for original reporting, not ready-made conclusions.</p></div><span className="period">{brief.story_angles.length} ANGLES</span></div>
          {brief.story_angles.map((angle,i)=><article className="editorial-angle" key={i}><span>0{i+1}</span><div><h4>{angle.label}</h4><p>{angle.angle}</p><small>{angle.why}</small></div></article>)}
        </div>
      </div>
      <div className="panel editorial-panel"><div className="panel-head"><div><h3>Evidence used</h3><p>Every recorded claim retains its original source attribution and limitations.</p></div><span className="period">{brief.evidence_register.length} RECORDS</span></div>
        {brief.evidence_register.length?<div className="editorial-evidence">{brief.evidence_register.map(item=><article key={item.id}><div><a href={item.source_url} target="_blank" rel="noreferrer">{item.source_title} <ArrowUpRight size={12}/></a><small>{item.publisher||'Publisher not specified'} · {item.category.replaceAll('_',' ')} · reliability {item.reliability}/5</small><p>{item.claim}</p>{item.limitations&&<small>Limitations: {item.limitations}</small>}</div></article>)}</div>:<p className="editorial-clear">No evidence has been registered yet. Add sources in the Research workspace before using this brief as a basis for publication.</p>}
      </div>
      <div className="panel editorial-cautions"><h3>Editorial safeguards</h3><ul>{brief.editorial_cautions.map((item,i)=><li key={i}>{item}</li>)}</ul><p>This brief is a research aid, not a publishable article. Verify every claim and add reporting before drafting.</p></div>
      <div className="editorial-footer"><span>Generated {new Date(brief.generated_at).toLocaleString()} · Research status: {brief.research_status.replaceAll('_',' ')}</span><button onClick={()=>{window.dispatchEvent(new CustomEvent("daily-obstruction-open-research"));}}>Open research desk</button></div>
    </>}
  </section>;
}

export default function App() {
  const [active, setActive] = useState('Dashboard');
  const [sub, setSub] = useState('Overview');
  const [query, setQuery] = useState('');
  useEffect(()=>{const handler=()=>{setActive('Research');setSub('Research queue');};window.addEventListener('daily-obstruction-open-research',handler);return()=>window.removeEventListener('daily-obstruction-open-research',handler);},[]);
  const current = nav.find(item => item.label === active);
  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><div className="mark">DO</div><div><strong>The Daily<br/>Obstruction</strong><small>EDITORIAL INTELLIGENCE</small></div></div>
      <label className="section-label">WORKSPACE</label><div className="workspace"><i/> Editorial desk <ChevronDown size={14}/></div>
      <label className="section-label">MONITORING</label>
      {nav.slice(0,4).map(({label,icon:Icon}) => <button key={label} className={active===label?'nav-link chosen':'nav-link'} onClick={()=>{setActive(label);setSub(nav.find(n=>n.label===label)!.subs[0]);}}><Icon size={17}/>{label}{label==='Conflicts'&&<span className="count">—</span>}</button>)}
      <label className="section-label later">PUBLISHING</label>
      {nav.slice(4).map(({label,icon:Icon}) => <button key={label} className={active===label?'nav-link chosen':'nav-link'} onClick={()=>{setActive(label);setSub(nav.find(n=>n.label===label)!.subs[0]);}}><Icon size={17}/>{label}</button>)}
      <div className="sidebar-bottom">
        <button className="nav-link" onClick={()=>{setActive('Settings');setSub('General')}}><Settings2 size={17}/>Settings</button>
        <button className="nav-link"><CircleHelp size={17}/>Documentation</button>
        <div className="profile"><div className="avatar">ED</div><div><b>Editorial desk</b><small>Administrator</small></div><ChevronDown size={14}/></div>
      </div>
    </aside>
    <main>
      <header className="topbar"><div className="crumb">Workspace <span>/</span> {active} <span>/</span> <b>{sub}</b></div><div className="tools"><div className="search"><Search size={15}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search conflicts, sources..."/></div><span className="badge">DEVELOPMENT</span></div></header>
      <nav className="subnav">{(current?.subs??['General','Preferences']).map(item=><button key={item} className={sub===item?'current':''} onClick={()=>setSub(item)}>{item}</button>)}</nav>
      {active==='Sources'?(sub==='Filtering rules'?<FilteringRules/>:<SourceManager tab={sub}/>):active==='Conflicts'?<ConflictWorkspace tab={sub}/>:active==='Research'?<ResearchWorkspace/>:active==='Editorial'?<EditorialWorkspace/>:<section className="content">
        <div className="heading"><div><div className="eyebrow">MONITORING WORKSPACE <span>•</span> EDITORIAL DESK</div><h1>{active==='Dashboard'?'Good evening.':active}</h1><p>{'Manage '+active.toLowerCase()+' across The Daily Obstruction.'}</p></div><button className="pipeline"><Activity size={15}/> Pipeline status <i/> Initialising</button></div>
        <div className="notice"><Sparkles size={18}/><div><b>Your editorial intelligence workspace</b><p>The monitoring pipeline is being built in stages. Sources can now be connected and their feeds collected automatically.</p></div><button onClick={()=>{setActive('Sources');setSub('All sources')}}>Manage sources <ArrowUpRight size={14}/></button></div>
        <div className="section-head"><div><h2>Monitoring overview</h2><p>Live metrics will appear as ingestion and analysis are enabled.</p></div><span className="period">TODAY <ChevronDown size={13}/></span></div>
        <div className="metrics">{[[Rss,'Articles collected','Conflict detection not enabled'],[ShieldAlert,'Active conflicts','Conflict detection not enabled'],[TrendingUp,'Media attention','Coverage tracking pending'],[BarChart3,'Editorial opportunities','Scoring not configured']].map(([Icon,label,note]:any)=><div className="metric" key={label}><div>{label}<Icon size={17}/></div><strong>—</strong><small>{note}</small></div>)}</div>
        <div className="columns">
          <div className="panel"><div className="panel-head"><div><h3>Editorial opportunities</h3><p>Conflicts surfaced by the monitoring pipeline</p></div><button>View all <ArrowUpRight size={14}/></button></div><div className="empty"><div><Waves size={22}/></div><b>Nothing to assess yet</b><p>Once conflict detection is enabled, detected conflicts and their attention discrepancy will appear here.</p></div></div>
          <div className="panel"><div className="panel-head"><div><h3>Pipeline activity</h3><p>Recent system events</p></div><Activity size={16}/></div>
            {[[ShieldAlert,'Conflict-first data model','Established as the core editorial aggregate'],[BookOpen,'Editorial principles','Source attribution and transparent scoring'],[Users,'Research architecture','Parties, stakes and evidence provenance'],[BarChart3,'Separate measurement tracks','Newsworthiness versus media attention']].map(([Icon,title,desc]:any)=><div className="activity-row" key={title}><span><Icon size={15}/></span><div><b>{title}</b><small>{desc}</small></div><time>M1</time></div>)}
          </div>
        </div>
        <div className="columns bottom">
          <div className="panel"><div className="panel-head"><div><h3>Coverage trends</h3><p>Attention across monitored publications</p></div></div><div className="chart"><span>Coverage data will appear when feeds are active</span></div></div>
          <div className="panel"><div className="panel-head"><div><h3>Editorial priorities</h3><p>What the system will look for</p></div></div>
            {[[ArrowDownRight,'Disproportionate attention','High coverage relative to assessed significance'],[ArrowUpRight,'Underreported developments','High significance with limited coverage'],[Globe2,'Useful wider context','Statistics, history and local societal impact']].map(([Icon,title,desc]:any)=><div className="priority" key={title}><Icon size={17}/><div><b>{title}</b><small>{desc}</small></div></div>)}
          </div>
        </div>
        <footer>THE DAILY OBSTRUCTION <span>Independent perspective. Evidence before emphasis.</span><span>v0.2 · M2 RSS</span></footer>
      </section>}
    </main>
  </div>;
}
