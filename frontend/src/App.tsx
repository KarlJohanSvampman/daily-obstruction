import { useEffect, useState, type FormEvent } from 'react';
import PublicNewspaper from './PublicNewspaper';
import { FEED_CATALOG } from './feedCatalog';
import { Activity, ArrowDownRight, ArrowUpRight, BarChart3, BookOpen, Check, ChevronDown, CircleHelp, FileText, Globe2, LayoutDashboard, Newspaper, Plus, RefreshCw, Rss, Search, Settings2, ShieldAlert, Sparkles, Trash2, TrendingUp, Users, Waves, X } from 'lucide-react';

type Source = { id:number; name:string; feed_url:string; publisher:string|null; language:string; category:string|null; enabled:boolean; polling_interval_minutes:number; last_fetched_at:string|null; last_success_at:string|null; last_error:string|null; created_at:string };
type Article = { id:number; title:string; url:string; summary:string|null; published_at:string|null; author:string|null };
const nav = [
  { label: 'Dashboard', icon: LayoutDashboard, subs: ['Overview', 'Pipeline activity'] },
  { label: 'Sources', icon: Rss, subs: ['All sources', 'Feed health', 'Filtering rules'] },
  { label: 'Conflicts', icon: ShieldAlert, subs: ['All conflicts', 'Candidate groups', 'Attention discrepancy', 'Underreported'] },
  { label: 'Monitoring', icon: Activity, subs: ['Change history', 'Development review'] },
  { label: 'Research', icon: Globe2, subs: ['Research queue', 'AI investigations', 'Statistics', 'Historical context'] },
  { label: 'Editorial', icon: FileText, subs: ['Story drafts', 'Review queue', 'Research briefs', 'Assessments', 'Instructions'] },
  { label: 'Publications', icon: Newspaper, subs: ['Articles', 'Daily editions', 'Weekly editions'] },
];

function SourceManager({tab}:{tab:string}) {
  const [sources,setSources] = useState<Source[]>([]);
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState('');
  const [showForm,setShowForm] = useState(false);
  const [showBulk,setShowBulk] = useState(false);
  const [busy,setBusy] = useState<number|null>(null);
  const [bulkBusy,setBulkBusy] = useState(false);
  const [articles,setArticles] = useState<Record<number,Article[]>>({});
  const [customUrls,setCustomUrls] = useState('');
  const [bulkReport,setBulkReport] = useState<any>(null);
  const categories=[...new Set(FEED_CATALOG.map(feed=>feed.category))];
  const [selectedCategories,setSelectedCategories]=useState<string[]>(categories);
  const selectedCatalog=FEED_CATALOG.filter(feed=>selectedCategories.includes(feed.category));
  const [form,setForm] = useState({name:'',feed_url:'',publisher:'',language:'en',category:'',polling_interval_minutes:30});
  const load = async () => { setLoading(true); try { const r=await fetch('/api/sources'); if(!r.ok) throw new Error('Could not load sources'); setSources(await r.json()); setError(''); } catch(e) { setError(e instanceof Error?e.message:'Request failed'); } finally { setLoading(false); } };
  useEffect(()=>{ void load(); },[]);
  const create = async (e:FormEvent) => { e.preventDefault(); setBusy(-1); try { const r=await fetch('/api/sources',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(form)}); const data=await r.json(); if(!r.ok) throw new Error(data.detail||'Could not add source'); setForm({name:'',feed_url:'',publisher:'',language:'en',category:'',polling_interval_minutes:30}); setShowForm(false); await load(); } catch(e) { setError(e instanceof Error?e.message:'Request failed'); } finally { setBusy(null); } };
  const importItems=async(items:any[])=>{
    if(!items.length){setError('No feed URLs were found to import.');return;}
    setBulkBusy(true);setError('');setBulkReport(null);
    try{
      const r=await fetch('/api/sources/bulk',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({items})});
      const data=await r.json();if(!r.ok)throw new Error(data.detail||'Bulk import failed');
      setBulkReport(data);await load();
    }catch(e){setError(e instanceof Error?e.message:'Bulk import failed');}
    finally{setBulkBusy(false);}
  };
  const importCatalogue=()=>void importItems(selectedCatalog.map(feed=>({name:feed.name,publisher:feed.name,feed_url:feed.url,language:'en',category:feed.category,polling_interval_minutes:30,enabled:true})));
  const importPasted=()=>{
    const items=customUrls.split(/\r?\n/).flatMap(line=>{
      const matches=line.match(/https?:\/\/[^\s`|)]+/g)||[];
      return matches.map(raw=>{
        const url=raw.replace(/[.,;]+$/,'');
        let name=url;try{name=new URL(url).hostname.replace(/^www\./,'');}catch{}
        return {name,publisher:name,feed_url:url,language:'en',category:'Imported list',polling_interval_minutes:30,enabled:true};
      });
    });
    void importItems(items);
  };
  const refresh = async (id:number) => { setBusy(id); try { const r=await fetch('/api/sources/'+id+'/refresh',{method:'POST'}); const data=await r.json(); if(!r.ok) throw new Error(data.detail||'Refresh failed'); if(data.status==='error') throw new Error(data.message||'Feed refresh failed'); await load(); } catch(e) { setError(e instanceof Error?e.message:'Refresh failed'); await load(); } finally { setBusy(null); } };
  const toggle = async (s:Source) => { setBusy(s.id); try { const r=await fetch('/api/sources/'+s.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled:!s.enabled})}); if(!r.ok) throw new Error('Could not update source'); await load(); } catch(e) { setError(e instanceof Error?e.message:'Update failed'); } finally { setBusy(null); } };
  const remove = async (s:Source) => { if(!window.confirm('Delete '+s.name+' and its stored feed articles?')) return; setBusy(s.id); try { const r=await fetch('/api/sources/'+s.id,{method:'DELETE'}); if(!r.ok) throw new Error('Could not delete source'); await load(); } catch(e) { setError(e instanceof Error?e.message:'Delete failed'); } finally { setBusy(null); } };
  const showArticles = async (id:number) => { if(articles[id]) { setArticles(old=>{const copy={...old};delete copy[id];return copy;}); return; } try { const r=await fetch('/api/sources/'+id+'/articles?limit=8'); if(!r.ok) throw new Error('Could not load articles'); const data:Article[]=await r.json(); setArticles(old=>({...old,[id]:data})); } catch(e) { setError(e instanceof Error?e.message:'Request failed'); } };
  const visible = sources;
  return <section className="content source-page">
    <div className="heading"><div><div className="eyebrow">MONITORING <span>•</span> RSS INGESTION</div><h1>{tab==='Feed health'?'Feed health':'News sources'}</h1><p>{tab==='Feed health'?'Monitor polling, successful fetches and source errors.':'Connect trusted reporting sources. Articles are retained with their original attribution and links.'}</p></div><div className="source-heading-actions"><button className="secondary-action" onClick={()=>{setShowBulk(v=>!v);setShowForm(false);}}><Rss size={15}/>{showBulk?'Close import':'Import feed list'}</button><button className="primary-action" onClick={()=>{setShowForm(v=>!v);setShowBulk(false);}}><Plus size={15}/>{showForm?'Close form':'Add source'}</button></div></div>
    {showBulk&&<div className="source-form bulk-import-panel">
      <div className="form-title"><div><b>Bulk RSS / Atom import</b><small>Choose from the 93 feeds in your supplied list, or paste your own feed URLs.</small></div><button type="button" onClick={()=>setShowBulk(false)}><X size={16}/></button></div>
      <div className="bulk-catalog-head"><b>Curated feed catalogue · {selectedCatalog.length} selected</b><div><button type="button" onClick={()=>setSelectedCategories(categories)}>Select all</button><button type="button" onClick={()=>setSelectedCategories([])}>Clear</button></div></div>
      <div className="bulk-category-grid">{categories.map(category=><label key={category}><input type="checkbox" checked={selectedCategories.includes(category)} onChange={e=>setSelectedCategories(old=>e.target.checked?[...old,category]:old.filter(item=>item!==category))}/><span>{category}</span><small>{FEED_CATALOG.filter(feed=>feed.category===category).length} feeds</small></label>)}</div>
      <div className="form-actions"><span>Selected feeds will be enabled and polled automatically by the RSS worker.</span><button type="button" className="primary-action" disabled={bulkBusy||!selectedCatalog.length} onClick={importCatalogue}>{bulkBusy?'Importing…':`Import ${selectedCatalog.length} selected feeds`}</button></div>
      <div className="bulk-paste"><label>Or paste a list of feed URLs<textarea rows={5} value={customUrls} onChange={e=>setCustomUrls(e.target.value)} placeholder={'One URL per line. You can paste URLs copied from a text or Markdown list.'}/></label><div className="form-actions"><span>Recognises plain URLs and URLs embedded in Markdown links.</span><button type="button" className="secondary-action" disabled={bulkBusy||!customUrls.trim()} onClick={importPasted}>Import pasted URLs</button></div></div>
      {bulkReport&&<div className="bulk-report"><b>Import complete</b><span>{bulkReport.created} added · {bulkReport.skipped} already configured · {bulkReport.invalid_count} rejected</span>{bulkReport.invalid?.length>0&&<details><summary>View rejected feeds</summary>{bulkReport.invalid.map((item:any,i:number)=><p key={i}><b>{item.name}</b> — {item.reason}</p>)}</details>}</div>}
      <p className="coverage-note">The supplied list includes Google News search feeds for Reuters, AP and CNN. These are search-result feeds, not direct publisher feeds. Feed availability can change; rejected or failing feeds remain visible in the import report or Feed health.</p>
    </div>}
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
type CandidateGroup = {lead_title:string;article_count:number;confidence:number;matching_terms:string[];articles:{id:number;title:string;url:string;summary:string|null;published_at:string|null;source_id:number;source_name:string}[]};
type ConflictDevelopment = {id:number;conflict_id:number;title:string;summary:string;development_type:string;occurred_at:string|null;status:string;confidence:number|null;articles:{id:number;title:string;url:string;published_at:string|null;publisher:string}[]};
type DiscrepancyItem = {conflict_id:number;title:string;status:string;newsworthiness_score:number|null;assessment_at:string|null;snapshot_days:number;unique_reporting_articles:number;outlet_days:number;window_days:number;newsworthiness_percentile:number|null;attention_percentile:number|null;discrepancy:number|null;triage_signal:'potentially_undercovered'|'potentially_overcovered'|'roughly_proportional'|'insufficient_data'};
type DiscrepancySummary = {comparison_basis:string;minimum_snapshot_days:number;comparable_conflict_count:number;items:DiscrepancyItem[];caveat:string};
type AttentionDetail = {conflict_id:number;title:string;window_days:number;period_start:string;period_end:string;article_count:number;unique_reporting_articles:number;repeated_article_count:number;outlet_days:number;publishers:{publisher:string;article_count:number;unique_reporting_articles:number;repeated_article_count:number}[];articles:{id:number;title:string;url:string;published_at:string;publisher:string;source_name:string}[];articles_truncated:boolean;missing_snapshot_days:string[];snapshot_history:{date:string;article_count:number;unique_outlet_count:number;repeated_article_count:number;confirmed_development_count:number;proposed_development_count:number;updated_at:string|null}[];caveat:string};


type MonitoringChange = {id:number;change_type:string;changed_fields:string[];before:Record<string,unknown>;after:Record<string,unknown>;detected_at:string;article:{id:number;title:string;url:string;published_at:string|null};source:{id:number;name:string;publisher:string|null};conflict_ids:number[];investigation_checked_at:string|null;investigation_conflict_ids:number[];development_checked_at:string|null;development_conflict_ids:number[]};
type ProposedDevelopment = ConflictDevelopment & {conflict_title:string};

function MonitoringWorkspace({tab}:{tab:string}) {
  const [changes,setChanges]=useState<MonitoringChange[]>([]);
  const [proposed,setProposed]=useState<ProposedDevelopment[]>([]);
  const [sinceHours,setSinceHours]=useState(72);
  const [changeKind,setChangeKind]=useState('all');
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState<number|null>(null);
  const [error,setError]=useState('');
  const load=async()=>{
    setLoading(true);
    try{
      const [cr,fr]=await Promise.all([fetch('/api/monitoring/changes?since_hours='+sinceHours+'&limit=200'),fetch('/api/conflicts')]);
      if(!cr.ok||!fr.ok)throw new Error('Could not load monitoring data');
      const changeData=await cr.json();
      const conflicts:TrackedConflict[]=await fr.json();
      setChanges(changeData.changes||[]);
      const tracked=conflicts.filter(c=>c.status==='active'||c.status==='review');
      const rows=await Promise.all(tracked.map(async conflict=>{
        const response=await fetch('/api/conflicts/'+conflict.id+'/developments');
        if(!response.ok)throw new Error('Could not load proposed developments');
        const items:ConflictDevelopment[]=await response.json();
        return items.filter(item=>item.status==='proposed').map(item=>({...item,conflict_title:conflict.title}));
      }));
      setProposed(rows.flat().sort((a,b)=>(b.occurred_at||'').localeCompare(a.occurred_at||'')));
      setError('');
    }catch(e){setError(e instanceof Error?e.message:'Monitoring request failed');}
    finally{setLoading(false);}
  };
  useEffect(()=>{void load();},[sinceHours]);
  const decide=async(item:ProposedDevelopment,status:'confirmed'|'rejected')=>{
    setBusy(item.id);
    try{
      const response=await fetch('/api/conflicts/developments/'+item.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status})});
      const data=await response.json();
      if(!response.ok)throw new Error(data.detail||'Could not update development');
      setProposed(old=>old.filter(row=>row.id!==item.id));
    }catch(e){setError(e instanceof Error?e.message:'Review action failed');}
    finally{setBusy(null);}
  };
  const visibleChanges=changes.filter(item=>changeKind==='all'||item.change_type===(changeKind==='content'?'content_updated':'metadata_updated'));
  const contentCount=changes.filter(item=>item.change_type==='content_updated').length;
  const metadataCount=changes.filter(item=>item.change_type==='metadata_updated').length;
  const handoff=(checkedAt:string|null,ids:number[])=>checkedAt?(ids.length?'Queued for '+ids.length+' conflict(s)':'Checked · no active linked conflicts'):'Pending';
  const displayValue=(value:unknown)=>value===null||value===undefined?'—':String(value);
  return <section className="content source-page monitoring-page">
    <div className="heading"><div><div className="eyebrow">MONITORING <span>•</span> CONTINUOUS NEWS FLOW</div><h1>{tab==='Development review'?'Development review':'Change history'}</h1><p>{tab==='Development review'?'Review AI-proposed developments extracted after material feed revisions. Nothing is confirmed without an editor.':'Inspect revisions to previously collected feed items and see the investigation handoffs they triggered.'}</p></div><button className="primary-action" onClick={()=>void load()}><RefreshCw size={14}/> Refresh monitoring</button></div>
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
    {tab==='Change history'?<>
      <div className="coverage-summary monitoring-summary"><div><strong>{changes.length}</strong><span>Detected revisions</span></div><div><strong>{contentCount}</strong><span>Content updates</span></div><div><strong>{metadataCount}</strong><span>Metadata corrections</span></div><div><strong>{changes.filter(x=>x.investigation_checked_at).length}</strong><span>Investigation checks</span></div></div>
      <div className="coverage-controls">Detection window <select value={sinceHours} onChange={e=>setSinceHours(Number(e.target.value))}><option value={24}>Last 24 hours</option><option value={72}>Last 72 hours</option><option value={168}>Last 7 days</option><option value={720}>Last 30 days</option></select><span>Up to 200 latest revision events</span><span className="monitoring-filter"><label>Type</label><select value={changeKind} onChange={e=>setChangeKind(e.target.value)}><option value="all">All revisions</option><option value="content">Content updates</option><option value="metadata">Metadata corrections</option></select></span></div>
      <div className="filter-guidance"><b>Signals, not confirmation</b><span>A feed revision records what a publisher's feed changed. It does not independently establish that the underlying event occurred, that a new development happened, or that its newsworthiness changed. Content revisions may trigger investigation; metadata-only corrections do not.</span></div>
      <div className="panel source-table-panel monitoring-list"><div className="panel-head"><div><h3>Observed feed revisions</h3><p>Before/after values are preserved for audit and later reassessment.</p></div></div>
        {loading?<div className="source-empty">Loading feed changes…</div>:visibleChanges.length===0?<div className="source-empty"><b>No revisions in this window</b><span>New and changed feed items will appear here after the next polling cycles.</span></div>:visibleChanges.map(item=><article className="monitoring-change" key={item.id}>
          <div className="monitoring-change-head"><div><span className={'status-pill '+(item.change_type==='content_updated'?'enabled':'paused')}>{item.change_type==='content_updated'?'Content updated':'Metadata updated'}</span><h4>{item.article.title}</h4><small>{item.source.name}{item.source.publisher?' · '+item.source.publisher:''} · {new Date(item.detected_at).toLocaleString()}</small></div><a href={item.article.url} target="_blank" rel="noreferrer">Open source <ArrowUpRight size={13}/></a></div>
          <div className="monitoring-fields">{item.changed_fields.map(field=><div key={field}><b>{field.replace(/_/g,' ')}</b><div><span>Before</span><p>{displayValue(item.before?.[field])}</p></div><div><span>After</span><p>{displayValue(item.after?.[field])}</p></div></div>)}</div>
          <div className="monitoring-handoffs"><span>Linked conflicts: <b>{item.conflict_ids.length?item.conflict_ids.map(id=>'#'+id).join(', '):'None'}</b></span><span>Investigation: <b>{handoff(item.investigation_checked_at,item.investigation_conflict_ids||[])}</b></span><span>Development extraction: <b>{handoff(item.development_checked_at,item.development_conflict_ids||[])}</b></span></div>
        </article>)}
      </div>
    </>:<>
      <div className="coverage-summary monitoring-summary"><div><strong>{proposed.length}</strong><span>Awaiting editor review</span></div><div><strong>{proposed.filter(x=>x.development_type==='decision').length}</strong><span>Proposed decisions</span></div><div><strong>{proposed.filter(x=>x.development_type==='event').length}</strong><span>Proposed events</span></div><div><strong>{proposed.filter(x=>x.articles.length>1).length}</strong><span>Multi-source proposals</span></div></div>
      <div className="filter-guidance"><b>Human confirmation required</b><span>These are AI-proposed timeline entries, not verified facts. Review the cited reporting and event description before confirming. Confidence is the model's estimate that an item is a distinct development, not proof that it is true.</span></div>
      <div className="panel source-table-panel monitoring-list"><div className="panel-head"><div><h3>Proposed conflict developments</h3><p>Only proposed items for active or review conflicts are shown.</p></div></div>
        {loading?<div className="source-empty">Loading proposed developments…</div>:proposed.length===0?<div className="source-empty"><b>No proposals awaiting review</b><span>Material revisions will be evaluated by the background worker and any distinct candidates will appear here.</span></div>:proposed.map(item=><article className="monitoring-proposal" key={item.id}>
          <div className="monitoring-change-head"><div><span className="status-pill paused">Proposed · not confirmed</span><h4>{item.title}</h4><small>{item.conflict_title} · {item.development_type}{item.occurred_at?' · '+new Date(item.occurred_at).toLocaleString():''}</small></div><span className="monitoring-confidence">{item.confidence===null?'Confidence unavailable':Math.round(item.confidence*100)+'% model confidence'}</span></div>
          <p>{item.summary}</p>
          <div className="monitoring-sources">{item.articles.map(article=><a key={article.id} href={article.url} target="_blank" rel="noreferrer"><b>{article.title}</b><span>{article.publisher} · {article.published_at?new Date(article.published_at).toLocaleString():'Date unavailable'}</span></a>)}</div>
          <div className="monitoring-review-actions"><button className="secondary-action" disabled={busy===item.id} onClick={()=>void decide(item,'rejected')}>Reject proposal</button><button className="primary-action" disabled={busy===item.id} onClick={()=>void decide(item,'confirmed')}><Check size={14}/> Confirm development</button></div>
        </article>)}
      </div>
    </>}
    <p className="coverage-note">Monitoring preserves feed provenance and separates publisher-reported changes, AI investigation, proposed timeline entries and editor-confirmed developments. Revisions are not counted as new articles or additional media outlets.</p>
  </section>;
}

function ConflictWorkspace({tab}:{tab:string}) {
  const [conflicts,setConflicts]=useState<TrackedConflict[]>([]);
  const [groups,setGroups]=useState<CandidateGroup[]>([]);
  const [discrepancy,setDiscrepancy]=useState<DiscrepancySummary|null>(null);
  const [attentionDetail,setAttentionDetail]=useState<AttentionDetail|null>(null);
  const [attentionDetailId,setAttentionDetailId]=useState<number|null>(null);
  const [attentionDetailLoading,setAttentionDetailLoading]=useState(false);
  const [coverageDays,setCoverageDays]=useState(30);
  const [coverageLoading,setCoverageLoading]=useState(false);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState<number|null>(null);
  const [error,setError]=useState('');
  const [titles,setTitles]=useState<Record<number,string>>({});
  const [descriptions,setDescriptions]=useState<Record<number,string>>({});
  const [developments,setDevelopments]=useState<Record<number,ConflictDevelopment[]>>({});
  const [developmentForms,setDevelopmentForms]=useState<Record<number,{title:string;summary:string;development_type:string;occurred_at:string;article_ids:number[]}>>({});
  const [developmentOpen,setDevelopmentOpen]=useState<Record<number,boolean>>({});
  const [developmentBusy,setDevelopmentBusy]=useState<number|null>(null);

  const load=async()=>{setLoading(true);try{const [cr,gr]=await Promise.all([fetch('/api/conflicts'),fetch('/api/conflicts/candidates')]);if(!cr.ok||!gr.ok)throw new Error('Could not load conflict data');setConflicts(await cr.json());const gd=await gr.json();setGroups(gd.groups||[]);setError('');}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setLoading(false);}};
  useEffect(()=>{void load();},[]);
  const loadCoverage=async()=>{setCoverageLoading(true);try{const r=await fetch('/api/attention-discrepancy?days='+coverageDays+'&minimum_snapshot_days=7');if(!r.ok)throw new Error('Could not load attention discrepancy data');setDiscrepancy(await r.json());}catch(e){setError(e instanceof Error?e.message:'Attention discrepancy request failed');}finally{setCoverageLoading(false);}};
  useEffect(()=>{if(tab==='Attention discrepancy'||tab==='Underreported')void loadCoverage();},[tab,coverageDays]);
  const toggleAttentionDetail=async(id:number)=>{
    if(attentionDetailId===id){setAttentionDetailId(null);setAttentionDetail(null);return;}
    setAttentionDetailId(id);setAttentionDetail(null);setAttentionDetailLoading(true);
    try{const r=await fetch('/api/conflicts/'+id+'/attention-detail?days='+coverageDays);if(!r.ok)throw new Error('Could not load article evidence');setAttentionDetail(await r.json());}
    catch(e){setError(e instanceof Error?e.message:'Could not load article evidence');setAttentionDetailId(null);}
    finally{setAttentionDetailLoading(false);}
  };
  const create=async(group:CandidateGroup,index:number)=>{setBusy(index);try{const r=await fetch('/api/conflicts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:(titles[index]||group.lead_title).trim(),description:descriptions[index]||'',article_ids:group.articles.map(a=>a.id)})});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not create conflict');await load();}catch(e){setError(e instanceof Error?e.message:'Create failed');}finally{setBusy(null);}};
  const setStatus=async(id:number,status:string)=>{setBusy(id);try{const r=await fetch('/api/conflicts/'+id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status})});if(!r.ok)throw new Error('Could not update conflict');await load();}catch(e){setError(e instanceof Error?e.message:'Update failed');}finally{setBusy(null);}};
  const loadDevelopments=async(id:number)=>{
    try{const r=await fetch('/api/conflicts/'+id+'/developments');if(!r.ok)throw new Error('Could not load developments');const data=await r.json();setDevelopments(old=>({...old,[id]:data}));}
    catch(e){setError(e instanceof Error?e.message:'Could not load developments');}
  };
  const saveDevelopment=async(conflict:TrackedConflict)=>{
    const form=developmentForms[conflict.id];if(!form||!form.title.trim()||!form.summary.trim())return;
    setDevelopmentBusy(conflict.id);
    try{
      const r=await fetch('/api/conflicts/'+conflict.id+'/developments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...form,occurred_at:form.occurred_at?new Date(form.occurred_at).toISOString():null})});
      const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not save development');
      setDevelopments(old=>({...old,[conflict.id]:[...(old[conflict.id]||[]),data].sort((a,b)=>(a.occurred_at||a.created_at).localeCompare(b.occurred_at||b.created_at))}));
      setDevelopmentForms(old=>({...old,[conflict.id]:{title:'',summary:'',development_type:'other',occurred_at:'',article_ids:[]}}));
    }catch(e){setError(e instanceof Error?e.message:'Could not save development');}
    finally{setDevelopmentBusy(null);}
  };
  const setDevelopmentStatus=async(id:number,conflictId:number,status:string)=>{
    setDevelopmentBusy(id);
    try{const r=await fetch('/api/conflicts/developments/'+id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status})});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not update development');setDevelopments(old=>({...old,[conflictId]:(old[conflictId]||[]).map(item=>item.id===id?data:item)}));}
    catch(e){setError(e instanceof Error?e.message:'Could not update development');}
    finally{setDevelopmentBusy(null);}
  };
  const candidatesTab=tab==='Candidate groups';
  const coverageTab=tab==='Attention discrepancy'||tab==='Underreported';
  if(coverageTab){
    const allRows=discrepancy?.items||[];
    const undercovered=allRows.filter(row=>row.triage_signal==='potentially_undercovered');
    const insufficient=allRows.filter(row=>row.triage_signal==='insufficient_data');
    const rows=tab==='Underreported'?undercovered:allRows;
    const signalLabel=(signal:DiscrepancyItem['triage_signal'])=>({potentially_undercovered:'Potentially undercovered',potentially_overcovered:'Potentially overcovered',roughly_proportional:'Roughly proportional',insufficient_data:'Insufficient data'}[signal]);
    const signalClass=(signal:DiscrepancyItem['triage_signal'])=>({potentially_undercovered:'undercovered',potentially_overcovered:'overcovered',roughly_proportional:'proportional',insufficient_data:'insufficient'}[signal]);
    return <section className="content source-page conflict-page discrepancy-page">
      <div className="heading"><div><div className="eyebrow">MONITORING <span>•</span> NEWSWORTHINESS VS ATTENTION</div><h1>{tab}</h1><p>{tab==='Attention discrepancy'?'Compare editor-assessed newsworthiness with independent reporting volume across tracked conflicts.':'Review conflicts whose assessed newsworthiness ranks materially above their monitored media attention.'}</p></div><button className="primary-action" onClick={()=>void loadCoverage()}><RefreshCw size={14}/> Refresh comparison</button></div>
      <div className="coverage-controls">Measurement window <select value={coverageDays} onChange={e=>setCoverageDays(Number(e.target.value))}><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option><option value={365}>Last 365 days</option></select><span>Minimum history: 7 snapshot days · UTC</span></div>
      {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
      {coverageLoading&&!discrepancy?<div className="panel source-empty">Comparing editorial assessments with measured attention…</div>:discrepancy&&<>
        <div className="coverage-summary discrepancy-summary"><div><strong>{discrepancy.comparable_conflict_count}</strong><span>Comparable conflicts</span></div><div><strong>{undercovered.length}</strong><span>Potentially undercovered</span></div><div><strong>{insufficient.length}</strong><span>Insufficient history / assessment</span></div></div>
        <div className="filter-guidance discrepancy-guidance"><b>How to read this comparison</b><span>{discrepancy.comparison_basis} A positive gap means the conflict ranks higher on assessed newsworthiness than on attention. A negative gap means it ranks higher on attention. This is a prioritisation aid—not a finding of bias or neglect.</span></div>
        <div className="panel source-table-panel"><div className="panel-head"><div><h3>{tab==='Underreported'?'Potentially undercovered conflicts':'Attention discrepancy by conflict'}</h3><p>Newsworthiness and attention are ranked separately on a 0–100 percentile scale.</p></div></div>
          {rows.length===0?<div className="source-empty"><b>{tab==='Underreported'?'No comparable undercoverage signals':'No tracked conflicts yet'}</b><span>{tab==='Underreported'?'No conflict currently meets the undercoverage threshold with enough historical data.':'Add tracked conflicts, editor assessments and daily snapshots to populate this comparison.'}</span></div>:rows.map(row=><div className="discrepancy-row" key={row.conflict_id}>
            <div className="discrepancy-title"><h4>{row.title}</h4><small>#{row.conflict_id} · {row.status} · {row.snapshot_days} snapshot days</small><span className={'discrepancy-badge '+signalClass(row.triage_signal)}>{signalLabel(row.triage_signal)}</span><button className="evidence-toggle" onClick={()=>void toggleAttentionDetail(row.conflict_id)}>{attentionDetailId===row.conflict_id?'Close evidence':'Inspect source evidence'}</button></div>
            <div className="discrepancy-metric"><b>{row.newsworthiness_score===null?'—':Math.round(row.newsworthiness_score)}</b><small>Newsworthiness score</small><span>{row.newsworthiness_percentile===null?'Not ranked':'P'+Math.round(row.newsworthiness_percentile)}</span></div>
            <div className="discrepancy-metric"><b>{row.unique_reporting_articles}</b><small>Unique reporting articles</small><span>{row.attention_percentile===null?'Not ranked':'P'+Math.round(row.attention_percentile)} · {row.outlet_days} outlet-days</span></div>
            <div className="discrepancy-gap"><b>{row.discrepancy===null?'—':(row.discrepancy>0?'+':'')+row.discrepancy}</b><small>Percentile gap</small></div>
          </div>)}
          {attentionDetailId!==null&&<div className="attention-evidence-panel">
            {attentionDetailLoading?<div className="source-empty">Loading linked reporting evidence…</div>:attentionDetail&&<>
              <div className="panel-head"><div><h3>Reporting evidence · {attentionDetail.title}</h3><p>{attentionDetail.period_start||'Selected window'} – {attentionDetail.period_end||''} · {attentionDetail.article_count} linked articles</p></div></div>
              <div className="attention-evidence-stats"><span><b>{attentionDetail.unique_reporting_articles}</b> unique reporting articles</span><span><b>{attentionDetail.repeated_article_count}</b> repeated copies</span><span><b>{attentionDetail.outlet_days}</b> outlet-days</span></div>
              <div className="attention-publisher-list"><h4>Publisher breakdown</h4>{attentionDetail.publishers.map(item=><div key={item.publisher}><b>{item.publisher}</b><span>{item.unique_reporting_articles} unique · {item.repeated_article_count} repeated · {item.article_count} total</span></div>)}</div>
              <div className="attention-article-list"><h4>Original source articles</h4>{attentionDetail.articles.map(article=><a key={article.id} href={article.url} target="_blank" rel="noreferrer"><b>{article.title}</b><span>{article.publisher} · {new Date(article.published_at).toLocaleString()}</span></a>)}</div>
              {attentionDetail.articles_truncated&&<p className="coverage-note">Showing the 100 most recent articles. The API reports that additional linked articles exist.</p>}
              {attentionDetail.missing_snapshot_days.length>0&&<p className="coverage-note">{attentionDetail.missing_snapshot_days.length} days have no recorded snapshot. They are unknown, not zero coverage.</p>}
              <p className="coverage-note">{attentionDetail.caveat}</p>
            </>}
          </div>}
        </div>
        {tab==='Underreported'&&insufficient.length>0&&<div className="panel source-table-panel"><div className="panel-head"><div><h3>Not yet comparable</h3><p>These conflicts need more snapshot history or an editorial assessment; they are not assumed to have low attention.</p></div></div>{insufficient.map(row=><div className="discrepancy-row insufficient-row" key={row.conflict_id}><div className="discrepancy-title"><h4>{row.title}</h4><small>#{row.conflict_id} · {row.snapshot_days} snapshot days</small></div><div className="discrepancy-metric"><b>{row.newsworthiness_score===null?'—':Math.round(row.newsworthiness_score)}</b><small>Newsworthiness score</small></div><div className="discrepancy-metric"><b>{row.unique_reporting_articles}</b><small>Observed unique articles</small></div><span className="discrepancy-badge insufficient">Insufficient data</span></div>)}</div>}
        <p className="coverage-note">{discrepancy.caveat} Attention counts exclude repeated syndicated copies. Snapshot history only begins when this feature is active; older periods are not backfilled or represented as zero.</p>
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
        <div className="development-panel">
          <div className="development-heading"><div><b>Conflict developments</b><small>Record distinct events, decisions and changes—not every repeated article.</small></div><button className="secondary-action" onClick={()=>{setDevelopmentOpen(old=>({...old,[conflict.id]:!old[conflict.id]}));if(!developments[conflict.id])void loadDevelopments(conflict.id);}}>{developmentOpen[conflict.id]?'Close':'View / add'}</button></div>
          {developmentOpen[conflict.id]&&<>
            {(developments[conflict.id]||[]).length===0?<p className="research-empty">No developments recorded yet.</p>:
              <div className="development-timeline">{developments[conflict.id].map(item=><article className="development-item" key={item.id}>
                <div className="development-item-head"><div><b>{item.title}</b><small>{item.occurred_at?new Date(item.occurred_at).toLocaleString():'Date not established'} · {item.development_type.replace('_',' ')}</small></div>
                <select value={item.status} disabled={developmentBusy===item.id} onChange={e=>void setDevelopmentStatus(item.id,conflict.id,e.target.value)}><option value="proposed">Proposed</option><option value="confirmed">Confirmed</option><option value="rejected">Rejected</option></select></div>
                <p>{item.summary}</p>{item.articles.length>0&&<div className="claim-references">{item.articles.map(article=><a key={article.id} href={article.url} target="_blank" rel="noreferrer">{article.publisher}: {article.title}</a>)}</div>}
              </article>)}</div>}
            <div className="development-form">
              <b>Add a distinct development</b>
              <label>Headline<input value={developmentForms[conflict.id]?.title||''} onChange={e=>setDevelopmentForms(old=>({...old,[conflict.id]:{title:e.target.value,summary:old[conflict.id]?.summary||'',development_type:old[conflict.id]?.development_type||'other',occurred_at:old[conflict.id]?.occurred_at||'',article_ids:old[conflict.id]?.article_ids||[]}}))} placeholder="What actually changed?"/></label>
              <label>What happened?<textarea rows={2} value={developmentForms[conflict.id]?.summary||''} onChange={e=>setDevelopmentForms(old=>({...old,[conflict.id]:{title:old[conflict.id]?.title||'',summary:e.target.value,development_type:old[conflict.id]?.development_type||'other',occurred_at:old[conflict.id]?.occurred_at||'',article_ids:old[conflict.id]?.article_ids||[]}}))} placeholder="Briefly describe the event and distinguish it from commentary or repetition."/></label>
              <div className="development-fields"><label>Type<select value={developmentForms[conflict.id]?.development_type||'other'} onChange={e=>setDevelopmentForms(old=>({...old,[conflict.id]:{title:old[conflict.id]?.title||'',summary:old[conflict.id]?.summary||'',development_type:e.target.value,occurred_at:old[conflict.id]?.occurred_at||'',article_ids:old[conflict.id]?.article_ids||[]}}))}><option value="event">Event</option><option value="decision">Decision</option><option value="statement">Statement</option><option value="impact">Impact</option><option value="negotiation">Negotiation</option><option value="other">Other</option></select></label><label>When did it happen?<input type="datetime-local" value={developmentForms[conflict.id]?.occurred_at||''} onChange={e=>setDevelopmentForms(old=>({...old,[conflict.id]:{title:old[conflict.id]?.title||'',summary:old[conflict.id]?.summary||'',development_type:old[conflict.id]?.development_type||'other',occurred_at:e.target.value,article_ids:old[conflict.id]?.article_ids||[]}}))}/></label></div>
              <label>Supporting articles <select multiple value={(developmentForms[conflict.id]?.article_ids||[]).map(String)} onChange={e=>setDevelopmentForms(old=>({...old,[conflict.id]:{title:old[conflict.id]?.title||'',summary:old[conflict.id]?.summary||'',development_type:old[conflict.id]?.development_type||'other',occurred_at:old[conflict.id]?.occurred_at||'',article_ids:Array.from(e.target.selectedOptions).map(option=>Number(option.value))}}))}>{conflict.articles.map(article=><option key={article.id} value={article.id}>{article.source_name}: {article.title}</option>)}</select></label>
              <button className="primary-action" disabled={developmentBusy===conflict.id||!developmentForms[conflict.id]?.title?.trim()||!developmentForms[conflict.id]?.summary?.trim()} onClick={()=>void saveDevelopment(conflict)}>{developmentBusy===conflict.id?'Saving…':'Save development for review'}</button>
            </div>
          </>}
        </div>
        <div className="candidate-articles">{conflict.articles.map(article=><div className="candidate-article" key={article.id}><div><a href={article.url} target="_blank" rel="noreferrer">{article.title}</a><small>{article.source_name} · {article.published_at?new Date(article.published_at).toLocaleDateString():'Date unavailable'}</small></div></div>)}</div>
      </div>)}
    </div>}
  </section>;
}


type ResearchConflict = {id:number;title:string;description:string|null};
type ResearchProfile = {conflict_id:number;overview:string|null;history:string|null;geographic_context:string|null;social_context:string|null;affected_population:string|null;open_questions:string|null;research_status:string;updated_at:string|null};
type ResearchParty = {id:number;name:string;party_type:string;role:string|null;position:string|null;interests:string|null;resources_and_constraints:string|null};
type ResearchEvidence = {id:number;category:string;claim:string;source_title:string;source_url:string;publisher:string|null;reliability:number;limitations:string|null;published_at:string|null;source_content?:string|null;retrieved_at?:string|null;content_hash?:string|null;content_type?:string|null;http_status?:number|null};
type ResearchAssessment = {id:number;impact:number;scale:number;severity:number;duration:number;proximity:number;public_interest:number;evidence_quality:number;score:number;rationale:string;assessed_at:string;methodology_version:string;methodology_snapshot?:any;reassessment_of_id:number|null;reassessment_reason:string|null;comparison_to_parent:{assessment_id:number;methodology_comparable:boolean;score_delta:number|null}|null;score_components:Record<string,{value:number;weight:number;contribution:number}>;change_from_previous:{methodology_comparable?:boolean;score_delta:number|null;confidence_delta:number;component_deltas:Record<string,number>|null}|null};
const emptyProfile=(id:number):ResearchProfile=>({conflict_id:id,overview:'',history:'',geographic_context:'',social_context:'',affected_population:'',open_questions:'',research_status:'in_progress',updated_at:null});
function ResearchWorkspace(){
  const [conflicts,setConflicts]=useState<ResearchConflict[]>([]);
  const [selected,setSelected]=useState<number>(0);
  const [profile,setProfile]=useState<ResearchProfile>(emptyProfile(0));
  const [parties,setParties]=useState<ResearchParty[]>([]);
  const [evidence,setEvidence]=useState<ResearchEvidence[]>([]);
  const [assessments,setAssessments]=useState<ResearchAssessment[]>([]);
  const [editions,setEditions]=useState<any[]>([]);
  const [retrievalProfileId,setRetrievalProfileId]=useState<number|''>('');
  const [retrievalBusy,setRetrievalBusy]=useState(false);
  const [retrievalReport,setRetrievalReport]=useState<any>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [partyForm,setPartyForm]=useState({name:'',party_type:'organisation',role:'',position:'',interests:'',resources_and_constraints:''});
  const [evidenceForm,setEvidenceForm]=useState({category:'background',claim:'',source_title:'',source_url:'',publisher:'',reliability:3,limitations:''});
  const [assessmentForm,setAssessmentForm]=useState({impact:3,scale:3,severity:3,duration:3,proximity:3,public_interest:3,evidence_quality:3,rationale:''});
  const [reassessmentParentId,setReassessmentParentId]=useState<number|null>(null);
  const [reassessmentReason,setReassessmentReason]=useState('');
  const [methodologyVersion,setMethodologyVersion]=useState('m44-v1');
  const loadConflicts=async()=>{try{const r=await fetch('/api/conflicts');if(!r.ok)throw new Error('Could not load tracked conflicts');const rows=await r.json();setConflicts(rows);if(rows.length&&!selected)setSelected(rows[0].id);}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setLoading(false);}};
  useEffect(()=>{void loadConflicts();void fetch('/api/publication-editions').then(r=>{if(!r.ok)throw new Error('Could not load national editions');return r.json();}).then((rows:any[])=>{const enabled=rows.filter(x=>x.enabled);setEditions(enabled);const preferred=enabled.find(x=>x.is_default)||enabled[0];if(preferred)setRetrievalProfileId(preferred.id);}).catch(e=>setError(e instanceof Error?e.message:'Could not load national editions'));},[]);
  const loadResearch=async(id:number)=>{setLoading(true);try{const r=await fetch('/api/conflicts/'+id+'/research');if(!r.ok)throw new Error('Could not load research');const data=await r.json();setProfile(data.profile);setParties(data.parties);setEvidence(data.evidence);setAssessments(data.assessments);setError('');}catch(e){setError(e instanceof Error?e.message:'Research request failed');}finally{setLoading(false);}};
  useEffect(()=>{if(selected)void loadResearch(selected);},[selected]);
  const retrieveOfficialSources=async()=>{if(!selected||!retrievalProfileId)return;setRetrievalBusy(true);setError('');setRetrievalReport(null);try{const r=await fetch('/api/conflicts/'+selected+'/research/retrieve?profile_id='+retrievalProfileId,{method:'POST'});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not retrieve institutional sources');setRetrievalReport(data);await loadResearch(selected);}catch(e){setError(e instanceof Error?e.message:'Institutional retrieval failed');}finally{setRetrievalBusy(false);}};
  const saveProfile=async(e:FormEvent)=>{e.preventDefault();setBusy(true);try{const r=await fetch('/api/conflicts/'+selected+'/research',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(profile)});if(!r.ok)throw new Error('Could not save research profile');setProfile(await r.json());setError('');}catch(e){setError(e instanceof Error?e.message:'Save failed');}finally{setBusy(false);}};
  const addParty=async(e:FormEvent)=>{e.preventDefault();setBusy(true);try{const r=await fetch('/api/conflicts/'+selected+'/parties',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(partyForm)});if(!r.ok)throw new Error('Could not add party');setPartyForm({name:'',party_type:'organisation',role:'',position:'',interests:'',resources_and_constraints:''});await loadResearch(selected);}catch(e){setError(e instanceof Error?e.message:'Add party failed');}finally{setBusy(false);}};
  const removeParty=async(id:number)=>{if(!window.confirm('Remove this party from the research record?'))return;const r=await fetch('/api/conflicts/'+selected+'/parties/'+id,{method:'DELETE'});if(r.ok)await loadResearch(selected);else setError('Could not remove party');};
  const addEvidence=async(e:FormEvent)=>{e.preventDefault();setBusy(true);try{const r=await fetch('/api/conflicts/'+selected+'/evidence',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(evidenceForm)});if(!r.ok)throw new Error('Could not add evidence record');setEvidenceForm({category:'background',claim:'',source_title:'',source_url:'',publisher:'',reliability:3,limitations:''});await loadResearch(selected);}catch(e){setError(e instanceof Error?e.message:'Add evidence failed');}finally{setBusy(false);}};
  const removeEvidence=async(id:number)=>{if(!window.confirm('Remove this evidence record?'))return;const r=await fetch('/api/conflicts/'+selected+'/evidence/'+id,{method:'DELETE'});if(r.ok)await loadResearch(selected);else setError('Could not remove evidence');};
  const addAssessment=async(e:FormEvent)=>{e.preventDefault();setBusy(true);try{const endpoint=reassessmentParentId?'/api/conflicts/'+selected+'/assessments/'+reassessmentParentId+'/reassess':'/api/conflicts/'+selected+'/assessments';const body=reassessmentParentId?{...assessmentForm,methodology_version:methodologyVersion,reassessment_reason:reassessmentReason}:assessmentForm;const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not save assessment');setAssessmentForm({...assessmentForm,rationale:''});setReassessmentParentId(null);setReassessmentReason('');await loadResearch(selected);}catch(e){setError(e instanceof Error?e.message:'Assessment failed');}finally{setBusy(false);}};
  const beginReassessment=(a:ResearchAssessment)=>{setReassessmentParentId(a.id);setMethodologyVersion('m44-v1');setReassessmentReason('');setAssessmentForm({impact:a.impact,scale:a.scale,severity:a.severity,duration:a.duration,proximity:a.proximity,public_interest:a.public_interest,evidence_quality:a.evidence_quality,rationale:''});};
  const scoreOptions=[1,2,3,4,5].map(v=>({value:String(v),label:String(v)}));
  if(loading&&!conflicts.length)return <section className="content"><div className="panel source-empty">Loading research workspace…</div></section>;
  return <section className="content source-page research-page">
    <div className="heading"><div><div className="eyebrow">CONFLICT INTELLIGENCE <span>•</span> RESEARCH DESK</div><h1>Research & significance</h1><p>Build a sourced picture of each conflict before judging its public importance.</p></div><button className="primary-action" onClick={()=>selected&&void loadResearch(selected)}><RefreshCw size={14}/> Refresh research</button></div>
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
    <div className="research-select"><label>Tracked conflict<select value={selected||''} onChange={e=>setSelected(Number(e.target.value))}><option value="">Choose a conflict</option>{conflicts.map(c=><option key={c.id} value={c.id}>{c.title} · {storyCounts[c.id]||0} {(storyCounts[c.id]||0)===1?'story':'stories'}</option>)}</select></label><span>Research notes, parties and assessments are stored against the selected conflict.</span></div>
    {!selected?<div className="panel source-empty"><b>No tracked conflicts yet</b><span>Confirm a candidate group in Conflicts before beginning research.</span></div>:<>
      <div className="panel research-panel institutional-retrieval"><div className="panel-head"><div><h3>Retrieve official institutional evidence</h3><p>Fetch the configured public-institution pages for this conflict and preserve their content and provenance.</p></div><span className="period">UP TO 5 SOURCES</span></div><div className="institutional-retrieval-controls"><label>National edition<select value={retrievalProfileId} onChange={e=>setRetrievalProfileId(e.target.value?Number(e.target.value):'')}><option value="">Choose an edition</option>{editions.map(edition=><option key={edition.id} value={edition.id}>{edition.title} · {edition.country_code}</option>)}</select></label><button className="primary-action" disabled={!retrievalProfileId||retrievalBusy||!editions.length} onClick={()=>void retrieveOfficialSources()}><Globe2 size={14}/>{retrievalBusy?'Retrieving…':'Retrieve official sources'}</button></div>{!editions.length&&<p className="coverage-note">No enabled national editions are configured. Add an edition and institution URLs in Settings → National editions first.</p>}{retrievalReport&&<div className="institutional-retrieval-report"><b>Retrieval complete</b><span>{retrievalReport.retrieved} new · {retrievalReport.unchanged} unchanged · {retrievalReport.failed} failed</span>{retrievalReport.results?.map((item:any,i:number)=><p key={i}><strong>{item.institution}</strong> · {item.status}{item.reason?' — '+item.reason:''}</p>)}<small>{retrievalReport.note}</small></div>}<p className="coverage-note">Only configured URLs are requested. Redirects are not followed, and unchanged content is not duplicated. Retrieved pages are research material, not automatic proof of a claim.</p></div>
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
          <div className="research-records">{evidence.map(item=><article key={item.id}><div><b><a href={item.source_url} target="_blank" rel="noreferrer">{item.source_title}</a></b><small>{item.publisher||'Publisher not specified'} · {item.category.replace('_',' ')} · reliability {item.reliability}/5</small><p>{item.claim}</p>{item.retrieved_at&&<small className="evidence-provenance">Retrieved {new Date(item.retrieved_at).toLocaleString()} · HTTP {item.http_status||'—'} · {item.content_type||'content type unavailable'}</small>}{item.content_hash&&<small className="evidence-provenance">SHA-256 · {item.content_hash}</small>}{item.source_content&&<details className="retrieved-source-content"><summary>View retrieved source content</summary><pre>{item.source_content}</pre></details>}{item.limitations&&<small>Limitations: {item.limitations}</small>}</div><button onClick={()=>void removeEvidence(item.id)} title="Remove evidence"><Trash2 size={14}/></button></article>)}{!evidence.length&&<p className="research-empty">No evidence sources recorded yet.</p>}</div>
        </div>
      </div>
      <div className="panel research-panel assessment-panel"><div className="panel-head"><div><h3>Newsworthiness assessment</h3><p>Rate the real-world significance independently of how often the media reports it.</p></div>{assessments[0]&&<div className="assessment-score"><strong>{assessments[0].score}</strong><small>/ 100 · latest assessment</small></div>}</div>
        <form className="assessment-form" onSubmit={addAssessment}>
          {([['impact','Human / societal impact'],['scale','Scale of people or systems affected'],['severity','Severity of consequences'],['duration','Expected duration'],['proximity','Geographic / civic proximity'],['public_interest','Public interest'] ] as [keyof typeof assessmentForm,string][]).map(([key,label])=><label key={key}>{label}<select value={assessmentForm[key]} onChange={e=>setAssessmentForm({...assessmentForm,[key]:Number(e.target.value)})}>{scoreOptions.map(o=><option key={o.value} value={o.value}>{o.value} · {['Very low','Low','Moderate','High','Very high'][Number(o.value)-1]}</option>)}</select></label>)}
          <label>Evidence quality / confidence<select value={assessmentForm.evidence_quality} onChange={e=>setAssessmentForm({...assessmentForm,evidence_quality:Number(e.target.value)})}>{scoreOptions.map(o=><option key={o.value} value={o.value}>{o.value} · {['Very weak','Weak','Mixed','Strong','Very strong'][Number(o.value)-1]}</option>)}</select></label>
          {reassessmentParentId&&<><label>Methodology version<select value={methodologyVersion} onChange={e=>setMethodologyVersion(e.target.value)}><option value="m44-v1">M44 versioned reassessment</option><option value="m40-v1">M40 original rubric</option></select></label><label className="assessment-rationale">Why reassess this snapshot?<textarea required minLength={10} value={reassessmentReason} onChange={e=>setReassessmentReason(e.target.value)} placeholder="Describe the new evidence, changed circumstances or reason for revisiting this assessment."/></label></>}
          <label className="assessment-rationale">Reasoning<textarea required minLength={10} value={assessmentForm.rationale} onChange={e=>setAssessmentForm({...assessmentForm,rationale:e.target.value})} placeholder="Explain the ratings, cite evidence IDs where useful, note uncertainty and what could change the assessment."/></label>
          <div className="assessment-form-actions">{reassessmentParentId&&<button type="button" className="secondary-action" onClick={()=>{setReassessmentParentId(null);setReassessmentReason('');}}>Cancel reassessment</button>}<button className="primary-action" disabled={busy}>{reassessmentParentId?'Save new reassessment snapshot':'Save assessment snapshot'}</button></div>
        </form>
        <div className="assessment-history">{assessments.map(a=><article key={a.id}><div className="assessment-history-head"><div><b>{a.score}/100</b><small>{new Date(a.assessed_at).toLocaleString()} · {a.methodology_version} · evidence confidence {a.evidence_quality}/5{a.reassessment_of_id?' · reassesses #'+a.reassessment_of_id:''}</small></div>{a.change_from_previous&&<span className={"assessment-change "+(a.change_from_previous.score_delta===null?"neutral":a.change_from_previous.score_delta>0?"positive":a.change_from_previous.score_delta<0?"negative":"neutral")}>{a.change_from_previous.score_delta===null?"Not comparable across methodology versions":(a.change_from_previous.score_delta>0?"+":"")+a.change_from_previous.score_delta+" points vs prior"}</span>}</div><p>{a.rationale}</p>{a.reassessment_reason&&<p><b>Reason for reassessment:</b> {a.reassessment_reason}</p>}<div className="assessment-card-actions"><button type="button" className="secondary-action" onClick={()=>beginReassessment(a)}>Reassess this snapshot</button></div><details className="assessment-breakdown"><summary>Score breakdown & dimension changes</summary><div className="assessment-component-list">{Object.entries(a.score_components).map(([key,item])=><div key={key}><span>{({impact:"Impact",scale:"Scale",severity:"Severity",duration:"Duration",proximity:"Proximity",public_interest:"Public interest"} as Record<string,string>)[key]||key}</span><b>{item.value}/5</b><small>{Math.round(item.weight*100)}% weight · +{item.contribution.toFixed(2)} points</small>{a.change_from_previous?.component_deltas&&<em className={a.change_from_previous.component_deltas[key]>0?"positive":a.change_from_previous.component_deltas[key]<0?"negative":"neutral"}>{a.change_from_previous.component_deltas[key]>0?"+":""}{a.change_from_previous.component_deltas[key]} vs prior</em>}</div>)}</div><p className="assessment-confidence-note">Evidence confidence: {a.evidence_quality}/5{a.change_from_previous?" · "+(a.change_from_previous.confidence_delta>0?"+":"")+a.change_from_previous.confidence_delta+" vs prior snapshot":" · baseline snapshot"}. Confidence is tracked separately and does not add points to newsworthiness.</p></details></article>)}{!assessments.length&&<p className="research-empty">No assessment snapshots yet. Complete research first, then record an explained assessment.</p>}</div>
        <p className="coverage-note">Score formula: impact 25%, scale 20%, severity 15%, duration 10%, proximity 10%, public interest 20%, mapped from 1–5 to 0–100. Evidence quality is stored separately as confidence and does not increase the score. Assessments are immutable snapshots; new assessments preserve the history.</p>
      </div>
    </>}
  </section>;
}



type InvestigationJob = {
  id:number; conflict_id:number; profile_id:number|null; status:string; attempts:number;
  result:any; last_error:string|null; created_at:string; started_at:string|null; completed_at:string|null;
};
function InvestigationAuthorityWorkspace({result}:{result:any}){
 const authority=result?.authority_investigation||{}, relevance=result?.editorial_relevance||{}, draft=result?.article_draft;
 const actors=Array.isArray(authority.actors)?authority.actors:[], relationships=Array.isArray(authority.relationships)?authority.relationships:[];
 const articleMap=new Map((result?.source_index||[]).map((x:any)=>[x.article_id,x]));
 const evidenceMap=new Map((result?.evidence_index||[]).map((x:any)=>[x.evidence_id,x]));
 const refs=(as:number[]=[],es:number[]=[])=><div className="authority-provenance">{[...as.map(id=>({kind:'Article',id,source:articleMap.get(id)})),...es.map(id=>({kind:'Research evidence',id,source:evidenceMap.get(id)}))].map((x:any,i:number)=><span key={x.kind+x.id+i}>{x.source?.url?<a href={x.source.url} target="_blank" rel="noreferrer">{x.source.title||x.source.publisher||x.kind+' #'+x.id} <ArrowUpRight size={11}/></a>:<small>{x.kind} #{x.id} · details unavailable</small>}</span>)}{!as.length&&!es.length&&<small>No source references attached.</small>}</div>;
 return <section className="authority-workspace">
  <div className="authority-workspace-heading"><div><span className="eyebrow">M42 · EDITORIAL DESK</span><h3>Authority &amp; consequence workspace</h3><p>Inspect who can act, the basis and limits of each relationship, and the evidence behind the draft.</p></div><span className="period">{relationships.length} RELATIONSHIPS</span></div>
  {relevance.reported_narrative||relevance.underlying_event||relevance.public_relevance?<div className="authority-relevance-grid">
   <article><small>REPORTED NARRATIVE</small><p>{relevance.reported_narrative||'Not recorded'}</p></article><article><small>UNDERLYING EVENT</small><p>{relevance.underlying_event||'Not established in this snapshot'}</p></article>
   <article><small>ACTION STATUS</small><strong className={'authority-status authority-status-'+(relevance.action_status||'unknown')}>{(relevance.action_status||'unknown').replace(/_/g,' ')}</strong><p>{relevance.what_changed||'No material change described.'}</p></article>
   <article><small>CONSEQUENCE MECHANISM</small><p>{relevance.consequence_mechanism||'Not demonstrated in this snapshot.'}</p></article><article><small>PUBLIC RELEVANCE</small><p>{relevance.public_relevance||'Not recorded'}</p></article>
   <article><small>RESEARCH COMPLETENESS</small><strong>{(relevance.research_completeness||'insufficient').replace(/_/g,' ')}</strong><p>Confidence: {typeof relevance.confidence==='number'?Math.round(relevance.confidence*100)+'%':'not rated'}</p></article>
  </div>:<p className="research-empty">This older investigation has no structured editorial-relevance snapshot.</p>}
  {relevance.coverage_gaps?.length>0&&<div className="authority-gap-list"><b>Coverage gaps that may change reader understanding</b><ul>{relevance.coverage_gaps.map((x:string,i:number)=><li key={i}>{x}</li>)}</ul></div>}
  {result?.article_evaluation&&<div className="authority-draft-evaluation">
   <div className="authority-workspace-heading"><div><span className="eyebrow">M45 · EDITORIAL QUALITY REVIEW</span><h3>Draft evaluation</h3><p>Advisory AI self-review against the sources supplied to this investigation.</p></div><span className="period">{result.article_evaluation.status==='complete'?(result.article_evaluation.overall_score+'/5'):'UNSCORED'}</span></div>
   <div className="authority-actor-grid"><article><small>REVIEW SIGNAL</small><b>{(result.article_evaluation.review_signal||'human_review_required').replace(/_/g,' ')}</b></article><article><small>ASSESSMENT STATUS</small><b>{(result.article_evaluation.status||'not provided').replace(/_/g,' ')}</b></article><article><small>EDITORIAL ISSUES</small><b>{(result.article_evaluation.issues||[]).length}</b></article></div>
   <div className="information-quality-dimensions">{Object.entries(result.article_evaluation.dimensions||{}).map(([key,value]:[string,any])=><article key={key}><small>{key.replace(/_/g,' ')}</small><b>{value.score===null?'—':value.score+'/5'}</b><p>{value.rationale||'No assessment supplied.'}</p>{refs(value.article_ids||[],value.research_evidence_ids||[])}</article>)}</div>
   {(result.article_evaluation.issues||[]).length>0&&<div className="authority-gap-list"><b>Editorial issues</b><ul>{result.article_evaluation.issues.map((issue:any,i:number)=><li key={i}><strong>{issue.severity.toUpperCase()} · {issue.category.replace(/_/g,' ')}</strong> — {issue.description}{refs(issue.article_ids||[],issue.research_evidence_ids||[])}</li>)}</ul></div>}
   {(result.article_evaluation.improvement_priorities||[]).length>0&&<div className="authority-gap-list"><b>Improvement priorities</b><ul>{result.article_evaluation.improvement_priorities.map((item:string,i:number)=><li key={i}>{item}</li>)}</ul></div>}
   <p className="coverage-note">{result.article_evaluation.caveat} This review does not replace human editorial approval.</p>
  </div>}
  <div className="authority-actor-grid"><article><small>DECISION OWNER</small><b>{authority.decision_owner||'Not identified'}</b></article><article><small>RESPONSIBLE ACTORS</small><p>{authority.responsible_actors?.length?authority.responsible_actors.join(', '):'Not identified'}</p></article><article><small>PRACTICAL AGENTS</small><p>{authority.practical_agents?.length?authority.practical_agents.join(', '):'Not identified'}</p></article></div>
  <div className="authority-actor-list"><h4>Actors</h4>{actors.length?actors.map((a:any,i:number)=><article key={a.existing_actor_id||a.name+i}><div><b>{a.name}</b><span>{a.actor_type||'other'}</span></div><p>{a.role||'Role not specified'}</p>{a.jurisdiction&&<small>Jurisdiction: {a.jurisdiction}</small>}{a.caveat&&<small>Caveat: {a.caveat}</small>}{refs(a.article_ids||[],a.evidence_ids||[])}</article>):<p className="research-empty">No actors recorded.</p>}</div>
  <div className="authority-relationship-list"><h4>Directed authority &amp; agency relationships</h4>{relationships.length?relationships.map((r:any,i:number)=><article key={i}><div className="authority-relationship-head"><b>{r.source_actor} <ArrowDownRight size={13}/> {r.target_actor}</b><span className={'authority-status authority-status-'+(r.status||'unknown')}>{(r.status||'unknown').replace(/_/g,' ')}</span></div><strong>{(r.relationship_type||'other').replace(/_/g,' ')}</strong><p>{r.description||'No description supplied.'}</p><div className="authority-detail-grid">{[['Legal / procedural basis',r.legal_basis],['Jurisdiction',r.jurisdiction],['Scope',r.scope],['Limitations',r.limitations],['Valid from',r.valid_from],['Valid to',r.valid_to],['Confidence',typeof r.confidence==='number'?Math.round(r.confidence*100)+'%':null]].filter(x=>x[1]).map(([label,value]:any)=><div key={label}><small>{label}</small><p>{value}</p></div>)}</div>{r.caveat&&<p className="authority-caveat">{r.caveat}</p>}{refs(r.article_ids||[],r.evidence_ids||[])}</article>):<p className="research-empty">No directed relationships recorded. Absence of a record is not proof that no relationship exists.</p>}</div>
  {authority.actual_action&&<div className="authority-finding"><small>ACTUAL ACTION RECORDED</small><p>{authority.actual_action}</p></div>}
  {authority.consequences?.length>0&&<div className="authority-finding"><small>PRACTICAL CONSEQUENCES</small><ul>{authority.consequences.map((x:string,i:number)=><li key={i}>{x}</li>)}</ul></div>}
  {(authority.open_questions?.length||relevance.unresolved_questions?.length||authority.research_gaps?.length)&&<div className="authority-open-questions"><h4>Open questions &amp; research gaps</h4><ul>{[...(authority.open_questions||[]),...(relevance.unresolved_questions||[]),...(authority.research_gaps||[])].map((x:string,i:number)=><li key={i}>{x}</li>)}</ul></div>}
  {draft&&<div className="authority-draft-preview"><div><small>AI-GENERATED DRAFT · NOT APPROVED</small><h4>{draft.headline}</h4>{draft.dek&&<p>{draft.dek}</p>}</div>{draft.editorial_angle&&<p><b>Editorial angle:</b> {draft.editorial_angle}</p>}<div className="authority-draft-body">{draft.body_markdown}</div>{refs(draft.source_article_ids||[],draft.research_evidence_ids||[])}</div>}
  <p className="coverage-note">These are recorded AI findings with source links, not independent verification. “Unknown” and “not established” remain distinct. Human editorial review is required.</p>
 </section>;
}

function InvestigationWorkspace(){
  const [conflicts,setConflicts]=useState<ResearchConflict[]>([]);
  const [editions,setEditions]=useState<any[]>([]);
  const [selected,setSelected]=useState<number|''>('');
  const [profileId,setProfileId]=useState<number|''>('');
  const [jobs,setJobs]=useState<InvestigationJob[]>([]);
  const [provider,setProvider]=useState<any>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [improving,setImproving]=useState<number|null>(null);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const load=async()=>{
    try{
      const [cr,er,sr]=await Promise.all([fetch('/api/conflicts'),fetch('/api/publication-editions'),fetch('/api/investigations/status')]);
      if(!cr.ok||!er.ok||!sr.ok)throw new Error('Could not load investigation workspace');
      const [cs,es,ss]=await Promise.all([cr.json(),er.json(),sr.json()]);
      setConflicts(cs);setEditions(es.filter((x:any)=>x.enabled));setProvider(ss.provider);
      setSelected(old=>old&&cs.some((x:ResearchConflict)=>x.id===old)?old:(cs[0]?.id??''));
    }catch(e){setError(e instanceof Error?e.message:'Request failed');}
    finally{setLoading(false);}
  };
  const loadJobs=async(id:number)=>{
    const r=await fetch('/api/conflicts/'+id+'/investigations');
    if(!r.ok)throw new Error('Could not load investigation history');
    setJobs(await r.json());
  };
  useEffect(()=>{void load();},[]);
  useEffect(()=>{if(selected){void loadJobs(selected).catch(e=>setError(e.message));}else setJobs([]);},[selected]);
  useEffect(()=>{
    if(!selected)return;
    const timer=window.setInterval(()=>{void loadJobs(selected).catch(()=>{});},15000);
    return()=>window.clearInterval(timer);
  },[selected]);
  const queue=async()=>{
    if(!selected)return;
    setBusy(true);setError('');setNotice('');
    try{
      const suffix=profileId?'?profile_id='+profileId:'';
      const r=await fetch('/api/conflicts/'+selected+'/investigations'+suffix,{method:'POST'});
      const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not queue investigation');
      await loadJobs(selected);
      setNotice(data.status==='completed'?'Existing completed analysis found.':'Investigation queued. The background worker will process it when an AI provider is configured.');
    }catch(e){setError(e instanceof Error?e.message:'Queue request failed');}
    finally{setBusy(false);}
  };
  const improveDraft=async(jobId:number)=>{
    setImproving(jobId);setError('');setNotice('');
    try{
      const r=await fetch('/api/investigations/'+jobId+'/improve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
      const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not improve the draft');
      const delta=data.comparison?.score_delta;
      setNotice('Draft revision '+data.story.revision_number+' saved. Evaluation: '+(data.comparison?.previous_score??'—')+'/5 → '+(data.comparison?.revised_score??'—')+'/5'+(delta===null||delta===undefined?'':' ('+(delta>0?'+':'')+delta+')')+'. Human editorial review is still required.');
      if(selected)await loadJobs(selected);
    }catch(e){setError(e instanceof Error?e.message:'Improvement failed');}
    finally{setImproving(null);}
  };
  const selectedConflict=conflicts.find(c=>c.id===selected);
  const completed=jobs.filter(j=>j.status==='completed').length;
  const queued=jobs.filter(j=>j.status==='queued'||j.status==='running').length;
  const renderList=(title:string,items:any[],empty:string)=> <div className="investigation-section"><h4>{title}</h4>{items?.length?<ul>{items.map((item:any,i)=><li key={i}>{typeof item==='string'?item:item.text||item.question||JSON.stringify(item)}</li>)}</ul>:<p className="research-empty">{empty}</p>}</div>;
  if(loading)return <section className="content"><div className="panel source-empty">Loading AI investigations…</div></section>;
  return <section className="content source-page investigation-page">
    <div className="heading"><div><div className="eyebrow">CONFLICT INTELLIGENCE <span>•</span> AI INVESTIGATION</div><h1>AI investigations</h1><p>Evidence-led scrutiny of monitored reporting: claims, omissions, competing perspectives and unanswered questions.</p></div><button className="pipeline"><i className={provider?.configured?'is-online':'is-stale'}/>{provider?.configured?'AI provider ready':'AI provider not configured'}</button></div>
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
    {notice&&<div className="story-notice"><Check size={14}/>{notice}</div>}
    <div className="research-select investigation-controls">
      <label>Tracked conflict<select value={selected} onChange={e=>setSelected(e.target.value?Number(e.target.value):'')}><option value="">Choose a conflict</option>{conflicts.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></label>
      <label>National edition<select value={profileId} onChange={e=>setProfileId(e.target.value?Number(e.target.value):'')}><option value="">Generic analysis</option>{editions.map(e=><option key={e.id} value={e.id}>{e.title} · {e.country_code}</option>)}</select></label>
      <button className="primary-action" disabled={!selected||busy} onClick={()=>void queue()}><Sparkles size={14}/>{busy?'Queuing…':'Run / queue analysis'}</button>
    </div>
    {!selected?<div className="panel source-empty"><b>No tracked conflicts yet</b><span>Confirm a conflict first; investigations are attached to a conflict and its original reporting.</span></div>:<>
      <div className="source-summary"><div><strong>{jobs.length}</strong><span>Investigation snapshots</span></div><div><strong>{queued}</strong><span>Queued / running</span></div><div><strong>{completed}</strong><span>Completed</span></div><div><strong>{provider?.configured?'Ready':'Offline'}</strong><span>AI provider</span></div></div>
      {!provider?.configured&&<div className="edition-caveat"><ShieldAlert size={15}/><div><b>Analysis is queued, not simulated</b><p>Configure AI_API_BASE_URL, AI_API_KEY and AI_MODEL in your .env file, then restart the stack. Until then, jobs remain queued and no placeholder analysis is shown.</p></div></div>}
      <div className="panel investigation-history"><div className="panel-head"><div><h3>{selectedConflict?.title}</h3><p>Analysis history · latest snapshots first. Refreshes automatically every 15 seconds.</p></div><button onClick={()=>void loadJobs(selected)}><RefreshCw size={13}/> Refresh</button></div>
        {!jobs.length?<div className="source-empty">No investigation snapshots yet. New conflicts are queued automatically; you can also queue one above.</div>:jobs.map(job=><article className="investigation-job" key={job.id}>
          <div className="investigation-job-head"><div><span className={'story-status '+(job.status==='completed'?'published':job.status==='failed'?'rejected':'draft')}>{job.status}</span><b>Investigation #{job.id}</b><small>{job.profile_id?'National edition profile #'+job.profile_id:'Generic edition'} · {new Date(job.created_at).toLocaleString()}</small></div><span>{job.attempts} attempt{job.attempts===1?'':'s'}</span></div>
          {job.last_error&&<div className="ops-error"><b>Processing error</b><p>{job.last_error}</p></div>}
          {job.result&&<div className="investigation-result">
            <div className="investigation-summary"><h4>Summary</h4><p>{job.result.summary||'No summary returned.'}</p><div className="intelligence-score-row">{job.result.newsworthiness?.score!==null&&job.result.newsworthiness?.score!==undefined&&<span className="period">Newsworthiness: {job.result.newsworthiness.score}/100</span>}{job.result.information_quality?.score!==null&&job.result.information_quality?.score!==undefined&&<span className="period">Information quality: {job.result.information_quality.score}/100</span>}</div>{job.result.information_quality?.rationale&&<p className="information-quality-rationale">{job.result.information_quality.rationale}</p>}{job.result.information_quality?.dimensions&&<div className="information-quality-dimensions">{Object.entries(job.result.information_quality.dimensions).map(([key,value])=><span key={key}><small>{key.replace(/_/g,' ')}</small><b>{value===null?'—':String(value)+'/5'}</b></span>)}</div>}{job.result.generated_article?.story_id&&<><div className="generated-article-notice"><Check size={14}/><div><b>AI article draft created</b><small>Story #{job.result.generated_article.story_id} · {job.result.generated_article.source_count} linked sources · saved in Editorial → Story drafts for review.</small></div></div>{job.result.generated_article.status==='draft'&&<div className="investigation-improvement-action"><button className="secondary-action" disabled={improving!==null||!provider?.configured} onClick={()=>void improveDraft(job.id)}><Sparkles size={14}/>{improving===job.id?'Improving draft…':'Improve draft from evaluation'}</button><small>Creates a new version, attempts relevant configured primary-source research, and preserves human-edited or reviewed drafts.</small></div>}</>}<small>{job.result.model||'AI model'} · {job.result.generated_at?new Date(job.result.generated_at).toLocaleString():''}</small></div>
            <InvestigationAuthorityWorkspace result={job.result}/>\n            <div className="investigation-section"><h4>Claims and evidence checks</h4>{job.result.claims?.length?(()=>{
              const claims=job.result.claims;
              const counts=claims.reduce((acc:any,claim:any)=>{const status=claim.verification?.status||'insufficient';acc[status]=(acc[status]||0)+1;return acc;},{});
              const articleMap=new Map((job.result.source_index||[]).map((source:any)=>[source.article_id,source]));
              const evidenceMap=new Map((job.result.evidence_index||[]).map((source:any)=>[source.evidence_id,source]));
              return <><div className="claim-audit-summary"><span>{claims.length} claims</span><span>{counts.supported||0} supported</span><span>{counts.contradicted||0} contradicted</span><span>{counts.mixed||0} mixed</span><span>{counts.insufficient||0} insufficient</span></div>{claims.map((claim:any,i:number)=>{
                const verification=claim.verification||{status:'insufficient',rationale:'This older analysis did not include a verification assessment.'};
                const references:any[]=[];
                const addReference=(kind:string,id:number,role:string)=>{
                  const source=kind==='Article'?articleMap.get(id):evidenceMap.get(id);
                  const existing=references.find(ref=>ref.kind===kind&&ref.id===id);
                  if(existing){if(!existing.roles.includes(role))existing.roles.push(role);}
                  else references.push({kind,id,source,roles:[role]});
                };
                (Array.isArray(claim.article_ids)?claim.article_ids:[]).forEach((id:number)=>addReference('Article',id,'cited for claim'));
                (Array.isArray(claim.evidence_ids)?claim.evidence_ids:[]).forEach((id:number)=>addReference('Institutional evidence',id,'cited for claim'));
                (verification.supporting_article_ids||[]).forEach((id:number)=>addReference('Article',id,'supporting'));
                (verification.contradicting_article_ids||[]).forEach((id:number)=>addReference('Article',id,'contradicting'));
                (verification.supporting_evidence_ids||[]).forEach((id:number)=>addReference('Institutional evidence',id,'supporting'));
                (verification.contradicting_evidence_ids||[]).forEach((id:number)=>addReference('Institutional evidence',id,'contradicting'));
                return <article className="claim-check" key={i}><div className="claim-check-head"><b>{claim.text}</b><span className={'story-status '+(verification.status==='supported'?'published':verification.status==='contradicted'?'rejected':'draft')}>{verification.status}</span></div>{claim.caveat&&<p>{claim.caveat}</p>}<p>{verification.rationale}</p>{references.length>0?<div className="claim-references">{references.map((ref:any,j:number)=><div key={j}><small>{ref.kind} #{ref.id} · {ref.roles.join(' / ')}</small>{ref.source?.url?<a href={ref.source.url} target="_blank" rel="noreferrer">{ref.source.title||ref.source.publisher||'Open source'} <ArrowUpRight size={12}/></a>:<span>Source details unavailable in this snapshot.</span>}</div>)}</div>:<p className="claim-evidence-warning">No source references are linked to this claim. Treat its verification as insufficient, regardless of the model's wording.</p>}</article>;
              })}</>;
            })():<p className="research-empty">No explicit claims were extracted.</p>}</div>
            {renderList('Missing context / omissions',job.result.omissions,'No omissions recorded.')}
            {renderList('Perspectives to include',job.result.perspectives,'No additional perspectives recorded.')}
            <div className="investigation-section"><h4>Research tasks</h4>{job.result.research_tasks?.length?job.result.research_tasks.map((task:any,i:number)=><article key={i}><b>{task.question}</b><p>{task.why_it_matters}</p>{task.institution_names?.length>0&&<small>Potential institutions: {task.institution_names.join(', ')} (research leads, not sources already checked)</small>}</article>):<p className="research-empty">No research tasks recorded.</p>}</div>
            {renderList('Uncertainties',job.result.uncertainties,'No uncertainty notes returned.')}
            <div className="investigation-section"><h4>Original reporting supplied to this analysis</h4>{job.result.source_index?.length?job.result.source_index.map((source:any)=><p key={source.article_id}><a href={source.url} target="_blank" rel="noreferrer">{source.title||'Original article'} <ArrowUpRight size={12}/></a><small>{source.publisher} · article #{source.article_id}</small></p>):<p className="research-empty">No source index supplied.</p>}</div>
            <p className="coverage-note">{job.result.newsworthiness?.caveat||'AI analysis is provisional. Media coverage is not a measure of real-world importance.'}</p>
          </div>}
        </article>)}
      </div>
      <p className="coverage-note">Scope: investigations can analyse stored article metadata and summaries plus retrieved institutional page content and research notes. Retrieval is limited to configured pages; it does not automatically discover datasets or independently verify every statement.</p>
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
          <div className="editorial-task-group"><b>Missing context</b>{brief.research_gaps.map((item,i)=><article key={'r'+i}><strong>{item.area.replace(/_/g,' ')}</strong><p>{item.task}</p></article>)}{!brief.research_gaps.length&&<p className="editorial-clear">Core context fields have been filled in.</p>}</div>
          <div className="editorial-task-group"><b>Evidence to find</b>{brief.evidence_gaps.map((item,i)=><article key={'e'+i}><strong>{item.category.replace(/_/g,' ')}</strong><p>{item.task}</p></article>)}{!brief.evidence_gaps.length&&<p className="editorial-clear">All suggested evidence categories are represented.</p>}</div>
          <div className="editorial-task-group"><b>Missing perspectives</b>{brief.perspective_gaps.map((item,i)=><article key={'p'+i}><strong>{item.actor||'Stakeholder mapping'}</strong><p>{item.task}</p></article>)}{!brief.perspective_gaps.length&&<p className="editorial-clear">Recorded actors have stated positions.</p>}</div>
        </div>
        <div className="panel editorial-panel"><div className="panel-head"><div><h3>Potential story angles</h3><p>Starting points for original reporting, not ready-made conclusions.</p></div><span className="period">{brief.story_angles.length} ANGLES</span></div>
          {brief.story_angles.map((angle,i)=><article className="editorial-angle" key={i}><span>0{i+1}</span><div><h4>{angle.label}</h4><p>{angle.angle}</p><small>{angle.why}</small></div></article>)}
        </div>
      </div>
      <div className="panel editorial-panel"><div className="panel-head"><div><h3>Evidence used</h3><p>Every recorded claim retains its original source attribution and limitations.</p></div><span className="period">{brief.evidence_register.length} RECORDS</span></div>
        {brief.evidence_register.length?<div className="editorial-evidence">{brief.evidence_register.map(item=><article key={item.id}><div><a href={item.source_url} target="_blank" rel="noreferrer">{item.source_title} <ArrowUpRight size={12}/></a><small>{item.publisher||'Publisher not specified'} · {item.category.replace(/_/g,' ')} · reliability {item.reliability}/5</small><p>{item.claim}</p>{item.limitations&&<small>Limitations: {item.limitations}</small>}</div></article>)}</div>:<p className="editorial-clear">No evidence has been registered yet. Add sources in the Research workspace before using this brief as a basis for publication.</p>}
      </div>
      <div className="panel editorial-cautions"><h3>Editorial safeguards</h3><ul>{brief.editorial_cautions.map((item,i)=><li key={i}>{item}</li>)}</ul><p>This brief is a research aid, not a publishable article. Verify every claim and add reporting before drafting.</p></div>
      <div className="editorial-footer"><span>Generated {new Date(brief.generated_at).toLocaleString()} · Research status: {brief.research_status.replace(/_/g,' ')}</span><button onClick={()=>{window.dispatchEvent(new CustomEvent("daily-obstruction-open-research"));}}>Open research desk</button></div>
    </>}
  </section>;
}


type StorySourceView = {id:number;source_article_id:number|null;research_evidence_id:number|null;source_label:string;source_url:string|null;publisher:string|null;usage_type:'supports'|'attributes'|'context'|'challenges';note:string|null;added_at:string};
type StoryRevisionView = {id:number;revision_number:number;snapshot:{content:{headline:string;dek:string|null;editorial_angle:string|null;body_markdown:string;author_name:string|null};status:string;source_references:StorySourceView[]};changed_by:string|null;change_note:string|null;created_at:string};
type StoryRecord = {id:number;conflict_id:number;headline:string;dek:string|null;editorial_angle:string|null;body_markdown:string;status:'draft'|'in_review'|'approved'|'published';author_name:string|null;reviewer_name:string|null;created_at:string;updated_at:string;submitted_at:string|null;approved_at:string|null;published_at:string|null;sources:StorySourceView[];revisions:{id:number;revision_number:number;changed_by:string|null;change_note:string|null;created_at:string}[]};
type StoryEvidenceChoice = {id:number;category:string;claim:string;source_title:string;source_url:string;publisher:string|null;reliability:number;limitations:string|null};
function StoryWorkspace({tab}:{tab:string}) {
  const [conflicts,setConflicts]=useState<TrackedConflict[]>([]);
  const [selectedConflict,setSelectedConflict]=useState<number|''>('');
  const [stories,setStories]=useState<StoryRecord[]>([]);
  const [storyCounts,setStoryCounts]=useState<Record<number,number>>({});
  const [selectedStory,setSelectedStory]=useState<number|''>('');
  const [evidence,setEvidence]=useState<StoryEvidenceChoice[]>([]);
  const [revisions,setRevisions]=useState<StoryRevisionView[]>([]);
  const [headline,setHeadline]=useState('');
  const [dek,setDek]=useState('');
  const [angle,setAngle]=useState('');
  const [body,setBody]=useState('');
  const [author,setAuthor]=useState('Editorial desk');
  const [newHeadline,setNewHeadline]=useState('');
  const [sourceChoice,setSourceChoice]=useState('');
  const [sourceRole,setSourceRole]=useState<'supports'|'attributes'|'context'|'challenges'>('supports');
  const [sourceNote,setSourceNote]=useState('');
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [readiness,setReadiness]=useState<any>(null);
  const [preview,setPreview]=useState(false);
  const conflict=conflicts.find(c=>c.id===selectedConflict);
  const story=stories.find(s=>s.id===selectedStory);
  const replaceStory=(updated:StoryRecord)=>{setStories(old=>[updated,...old.filter(s=>s.id!==updated.id)].sort((a,b)=>b.updated_at.localeCompare(a.updated_at)));setSelectedStory(updated.id);};
  const loadConflicts=async()=>{
    setLoading(true);
    try {
      const [conflictResponse,storyResponse]=await Promise.all([
        fetch('/api/conflicts'),
        fetch('/api/stories'),
      ]);
      if(!conflictResponse.ok||!storyResponse.ok)throw new Error('Could not load tracked conflicts and story drafts');
      const [rows,allStories]=await Promise.all([conflictResponse.json(),storyResponse.json()]) as [TrackedConflict[],StoryRecord[]];
      const counts=allStories.reduce((result,story)=>({...result,[story.conflict_id]:(result[story.conflict_id]||0)+1}),{} as Record<number,number>);
      setConflicts(rows);
      setStoryCounts(counts);
      if(rows.length)setSelectedConflict(old=>old&&rows.some(c=>c.id===old)?old:(rows.find(c=>(counts[c.id]||0)>0)?.id??rows[0].id));
      else setSelectedConflict('');
      setError('');
    } catch(e) {setError(e instanceof Error?e.message:'Request failed');}
    finally {setLoading(false);}
  };
  useEffect(()=>{void loadConflicts();},[]);
  const loadConflictData=async(id:number)=>{
    setLoading(true);
    try {
      const [sr,rr]=await Promise.all([fetch('/api/stories?conflict_id='+id),fetch('/api/conflicts/'+id+'/research')]);
      if(!sr.ok||!rr.ok)throw new Error('Could not load story drafts or research evidence');
      const [storyRows,research]=await Promise.all([sr.json(),rr.json()]);
      setStories(storyRows);
      setEvidence(research.evidence||[]);
      setSelectedStory(old=>old&&storyRows.some((s:StoryRecord)=>s.id===old)?old:(storyRows[0]?.id??''));
      setRevisions([]);
      setError('');
    } catch(e) {setError(e instanceof Error?e.message:'Could not load conflict workspace');}
    finally {setLoading(false);}
  };
  useEffect(()=>{if(selectedConflict)void loadConflictData(selectedConflict);else{setStories([]);setEvidence([]);setSelectedStory('');}},[selectedConflict]);
  useEffect(()=>{
    if(story){setHeadline(story.headline);setDek(story.dek||'');setAngle(story.editorial_angle||'');setBody(story.body_markdown||'');setAuthor(story.author_name||'Editorial desk');}
    else {setHeadline('');setDek('');setAngle('');setBody('');}
  },[selectedStory,stories]);
  useEffect(()=>{
    if(!selectedStory){setReadiness(null);return;}
    let cancelled=false;
    void fetch('/api/stories/'+selectedStory+'/publication-readiness')
      .then(async r=>{if(!r.ok)throw new Error('Could not load evidence quality audit');return r.json();})
      .then(data=>{if(!cancelled)setReadiness(data);})
      .catch(()=>{if(!cancelled)setReadiness(null);});
    return()=>{cancelled=true;};
  },[selectedStory,story?.sources.length,story?.status]);
  useEffect(()=>{
    if(!selectedStory){setRevisions([]);return;}
    let cancelled=false;
    void fetch('/api/stories/'+selectedStory+'/revisions').then(async r=>{if(!r.ok)throw new Error('Could not load revision history');return r.json();}).then(rows=>{if(!cancelled)setRevisions(rows);}).catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:'Revision history unavailable');});
    return()=>{cancelled=true;};
  },[selectedStory,story?.revisions.length]);
  const createStory=async(e:FormEvent)=>{
    e.preventDefault();if(!selectedConflict)return;
    setBusy(true);setError('');setNotice('');
    try{
      const r=await fetch('/api/stories',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({conflict_id:selectedConflict,headline:newHeadline,author_name:author})});
      const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not create draft');
      setNewHeadline('');replaceStory(data);setNotice('Draft created. Add context, reporting and source references before review.');
    }catch(e){setError(e instanceof Error?e.message:'Could not create draft');}
    finally{setBusy(false);}
  };
  const saveStory=async()=>{
    if(!story)return;
    setBusy(true);setError('');setNotice('');
    try{
      const r=await fetch('/api/stories/'+story.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({headline,dek:dek||null,editorial_angle:angle||null,body_markdown:body,author_name:author,change_note:'Editorial desk saved draft'})});
      const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not save story');
      replaceStory(data);setNotice('Draft saved and revision recorded.');
    }catch(e){setError(e instanceof Error?e.message:'Could not save draft');}
    finally{setBusy(false);}
  };
  const addSource=async(e:FormEvent)=>{
    e.preventDefault();if(!story||!sourceChoice)return;
    const [kind,idText]=sourceChoice.split(':');
    const payload=kind==='article'?{source_article_id:Number(idText),usage_type:sourceRole,note:sourceNote||null}:{research_evidence_id:Number(idText),usage_type:sourceRole,note:sourceNote||null};
    setBusy(true);setError('');setNotice('');
    try{
      const r=await fetch('/api/stories/'+story.id+'/sources',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not attach source');
      setSourceChoice('');setSourceNote('');await reloadStory(story.id);setNotice('Source attached and revision recorded.');
    }catch(e){setError(e instanceof Error?e.message:'Could not attach source');}
    finally{setBusy(false);}
  };
  const reloadStory=async(id:number)=>{
    const r=await fetch('/api/stories/'+id);if(!r.ok)throw new Error('Could not reload story');
    const data=await r.json();replaceStory(data);
  };
  const removeSource=async(sourceId:number)=>{
    if(!story)return;
    setBusy(true);setError('');setNotice('');
    try{const r=await fetch('/api/stories/'+story.id+'/sources/'+sourceId,{method:'DELETE'});if(!r.ok){const d=await r.json();throw new Error(d.detail||'Could not remove source');}await reloadStory(story.id);setNotice('Source removed and revision recorded.');}
    catch(e){setError(e instanceof Error?e.message:'Could not remove source');}
    finally{setBusy(false);}
  };
  const transition=async(target_status:string)=>{
    if(!story)return;
    if(target_status==='published'&&!window.confirm('Publish this story? Published stories are locked against further editing.'))return;
    setBusy(true);setError('');setNotice('');
    try{
      const r=await fetch('/api/stories/'+story.id+'/transition',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({target_status,reviewer_name:author,change_note:'Editorial workflow: '+target_status})});
      const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not change story status');
      replaceStory(data);setNotice('Story moved to '+target_status.replace('_',' ')+'.');
    }catch(e){setError(e instanceof Error?e.message:'Workflow transition failed');}
    finally{setBusy(false);}
  };
  const articleOptions=conflict?.articles||[];
  const canEdit=story?.status!=='published';
  if(loading&&!conflicts.length)return <section className="content"><div className="panel source-empty">Loading editorial desk…</div></section>;
  return <section className="content source-page story-workspace">
    <div className="heading"><div><div className="eyebrow">EDITORIAL DESK <span>•</span> M6 STORY PRODUCTION</div><h1>{tab==='Review queue'?'Review queue':'Story drafts'}</h1><p>Write conflict-linked reporting, keep every source attributable and preserve the revision trail.</p></div><button className="primary-action" onClick={()=>{if(selectedConflict)void loadConflictData(selectedConflict);}}><RefreshCw size={14}/> Refresh</button></div>
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}
    {notice&&<div className="story-notice"><Check size={14}/>{notice}<button onClick={()=>setNotice('')}><X size={13}/></button></div>}
    <div className="story-toolbar">
      <label>Conflict<select value={selectedConflict} onChange={e=>setSelectedConflict(e.target.value?Number(e.target.value):'')}><option value="">Choose a tracked conflict</option>{conflicts.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></label>
      <label>Story<select value={selectedStory} onChange={e=>setSelectedStory(e.target.value?Number(e.target.value):'')}><option value="">Choose a story</option>{stories.map(s=><option key={s.id} value={s.id}>{s.headline} · {s.status.replace('_',' ')}</option>)}</select></label>
      {story&&<span className={'story-status '+story.status}>{story.status.replace('_',' ')}</span>}
    </div>
    {!selectedConflict?<div className="panel source-empty"><FileText size={24}/><b>No tracked conflicts yet</b><span>Confirm a candidate group in Conflicts before drafting a story.</span></div>:<>
      <form className="story-create" onSubmit={createStory}>
        <label>Start a new story<input required minLength={5} maxLength={500} value={newHeadline} onChange={e=>setNewHeadline(e.target.value)} placeholder="Working headline for this conflict"/></label>
        <button className="primary-action" disabled={busy||newHeadline.trim().length<5}><Plus size={14}/> Create draft</button>
      </form>
      {loading?<div className="panel source-empty">Loading stories and evidence…</div>:!stories.length?<div className="panel source-empty"><FileText size={24}/><b>No stories for this conflict</b><span>Create a draft above to begin the reporting and editing workflow.</span></div>:!story?<div className="panel source-empty">Choose a story to edit.</div>:<>
        <div className="story-layout">
          <div className="story-main">
            <div className="panel story-editor">
              <div className="panel-head"><div><h3>Story manuscript</h3><p>Original reporting should distinguish sourced facts, attributed claims and analysis.</p></div><button onClick={()=>setPreview(v=>!v)}>{preview?'Edit manuscript':'Preview'}</button></div>
              {preview?<div className="story-preview"><div className="eyebrow">PUBLICATION PREVIEW · {story.status.toUpperCase()}</div><h1>{headline||'Untitled story'}</h1>{dek&&<p className="story-dek">{dek}</p>}<p className="story-byline">By {author||'Editorial desk'} · {conflict?.title}</p>{angle&&<aside><b>Editorial angle</b><p>{angle}</p></aside>}<pre>{body||'The story body will appear here.'}</pre></div>:<>
                <label>Headline<input value={headline} minLength={5} maxLength={500} onChange={e=>setHeadline(e.target.value)} disabled={!canEdit}/></label>
                <label>Standfirst / dek<textarea value={dek} maxLength={2000} onChange={e=>setDek(e.target.value)} placeholder="A concise summary that tells readers why this matters." disabled={!canEdit}/></label>
                <label>Editorial angle<textarea value={angle} maxLength={12000} onChange={e=>setAngle(e.target.value)} placeholder="What is the central question? What context or evidence changes how this story should be understood?" disabled={!canEdit}/></label>
                <label>Article body <span className="field-hint">Markdown supported · preserve attribution and uncertainty</span><textarea className="story-body-input" value={body} maxLength={100000} onChange={e=>setBody(e.target.value)} placeholder={'## What happened\\n\\nSet out verified facts and cite the reporting sources in the source register.\\n\\n## What is disputed\\n\\nAttribute claims to the people or institutions making them.\\n\\n## Why it matters\\n\\nExplain the wider consequences and what remains unknown.'} disabled={!canEdit}/></label>
                <div className="story-editor-actions"><span>{story.updated_at?'Last saved '+new Date(story.updated_at).toLocaleString():'Unsaved draft'}</span><button type="button" className="primary-action" disabled={busy||!canEdit||headline.trim().length<5} onClick={()=>void saveStory()}><Check size={14}/> Save draft</button></div>
              </>}
              {!canEdit&&<div className="story-locked">This story is published and locked. Create a separate draft to prepare a correction or update.</div>}
            </div>
            <div className="panel story-editor"><div className="panel-head"><div><h3>Source register</h3><p>Attach original feed articles and research evidence to this story.</p></div><span className="period">{story.sources.length} SOURCES</span></div>
              {canEdit&&<form className="story-source-form" onSubmit={addSource}>
                <label>Source<select required value={sourceChoice} onChange={e=>setSourceChoice(e.target.value)}><option value="">Choose linked article or evidence</option><optgroup label="Conflict-linked news articles">{articleOptions.map(a=><option key={'a'+a.id} value={'article:'+a.id}>{a.source_name} — {a.title}</option>)}</optgroup><optgroup label="Research evidence">{evidence.map(ev=><option key={'e'+ev.id} value={'evidence:'+ev.id}>{ev.source_title} — {ev.category.replace(/_/g,' ')}</option>)}</optgroup></select></label>
                <label>Use in story<select value={sourceRole} onChange={e=>setSourceRole(e.target.value as typeof sourceRole)}><option value="supports">Supports a factual point</option><option value="attributes">Attributed statement / claim</option><option value="context">Background context</option><option value="challenges">Challenges or contradicts</option></select></label>
                <label>Editorial note<input value={sourceNote} onChange={e=>setSourceNote(e.target.value)} placeholder="What does this source establish or not establish?"/></label>
                <button className="primary-action" disabled={busy||!sourceChoice}><Plus size={13}/> Attach source</button>
              </form>}
              <div className="story-source-list">{story.sources.map(s=><article key={s.id}><div><a href={s.source_url||'#'} target="_blank" rel="noreferrer">{s.source_label} <ArrowUpRight size={12}/></a><small>{s.publisher||'Publisher not specified'} · {s.usage_type.replace('_',' ')} · added {new Date(s.added_at).toLocaleDateString()}</small>{s.note&&<p>{s.note}</p>}</div>{canEdit&&<button disabled={busy} onClick={()=>void removeSource(s.id)} title="Remove source"><Trash2 size={14}/></button>}</article>)}{!story.sources.length&&<p className="research-empty">No source references attached. Add reporting and research evidence before submitting this story for review.</p>}</div>
            </div>
          </div>
          <aside className="story-side">
            <div className="panel story-side-panel evidence-audit-panel"><div className="panel-head"><div><h3>Evidence quality audit</h3><p>Editorial warnings, not automatic fact checks</p></div><span className="period">{readiness?.evidence_profile?.source_count??story.sources.length} SOURCES</span></div>
              {readiness?<><div className="evidence-audit-stats"><div><b>{readiness.evidence_profile.unique_publishers}</b><small>Publishers</small></div><div><b>{readiness.evidence_profile.article_sources}</b><small>News articles</small></div><div><b>{readiness.evidence_profile.research_sources}</b><small>Research records</small></div></div>
                <div className="evidence-role-counts">{Object.entries(readiness.evidence_profile.usage_counts).map(([key,value])=><span key={key}>{key}: <b>{String(value)}</b></span>)}</div>
                {readiness.quality_warnings.length?<div className="evidence-audit-warnings">{readiness.quality_warnings.map((warning:any)=><p key={warning.key}><ShieldAlert size={12}/>{warning.message}</p>)}</div>:<p className="evidence-audit-clear"><Check size={13}/> No configured evidence-quality warnings.</p>}
                <small className="story-workflow-hint">Publisher diversity is a clue, not proof of independent reporting. Review source content and limitations directly.</small>
              </>:<p className="research-empty">Evidence audit is loading…</p>}
            </div>
            <div className="panel story-side-panel"><div className="panel-head"><div><h3>Workflow</h3><p>Explicit editorial sign-off</p></div></div><label>Author / editor<input value={author} onChange={e=>setAuthor(e.target.value)} disabled={!canEdit}/></label>
              <div className="story-workflow-actions">
                {story.status==='draft'&&<button className="primary-action" disabled={busy||story.sources.length===0||headline.trim().length<5} onClick={()=>void transition('in_review')}>Submit for review</button>}
                {story.status==='in_review'&&<><button disabled={busy} onClick={()=>void transition('draft')}>Return to draft</button><button className="primary-action" disabled={busy} onClick={()=>void transition('approved')}>Approve story</button></>}
                {story.status==='approved'&&<><button disabled={busy} onClick={()=>void transition('in_review')}>Reopen review</button><button className="primary-action" disabled={busy} onClick={()=>void transition('published')}>Publish & lock</button></>}
                {story.status==='published'&&<p className="story-locked">Published {story.published_at?new Date(story.published_at).toLocaleString():''}. This record is immutable.</p>}
              </div>
              {story.status==='draft'&&<small className="story-workflow-hint">{story.sources.length?'A source register is present.':'Attach at least one source before submitting for review.'}</small>}
              {story.status==='approved'&&<small className="story-workflow-hint">Publishing locks this story record. A correction should be drafted as a new story.</small>}
            </div>
            <div className="panel story-side-panel"><div className="panel-head"><div><h3>Revision history</h3><p>Immutable content and source snapshots</p></div><span className="period">{revisions.length} VERSIONS</span></div>
              <div className="story-revisions">{revisions.map(r=><article key={r.id}><b>Revision {r.revision_number}</b><small>{r.change_note||'Saved change'} · {new Date(r.created_at).toLocaleString()}</small><span>{r.snapshot.status.replace('_',' ')} · {r.snapshot.source_references.length} source references</span></article>)}{!revisions.length&&<p className="research-empty">No revision history available.</p>}</div>
            </div>
            <div className="story-side-note"><ShieldAlert size={15}/><p>Drafting is not fact-checking. Verify claims independently, represent relevant parties fairly, disclose uncertainty and preserve the publisher's original link.</p></div>
          </aside>
        </div>
      </>}
    </>}
  </section>;
}



type EditionArticle = {article_id:number;title:string;url:string;publisher:string;source_name:string;published_at:string|null;summary:string|null};
type EditionConflict = {conflict_id:number;title:string;description:string|null;article_count:number;outlets:string[];outlet_count:number;articles:EditionArticle[];newsworthiness_score:number|null;assessment_rationale:string|null;assessment_date:string|null;own_story:{id:number;headline:string;url:string;published_at:string|null}|null};
type EditionRecord = {id:number;edition_type:'daily'|'weekly';period_start:string;period_end:string;title:string;summary:string;content:{coverage_note:string;newsworthiness_note:string;most_covered:EditionConflict[];underreported_signals:EditionConflict[];conflicts_in_period:number;articles_in_period:number;outlets_in_period:number};status:'draft'|'published';generated_at:string;published_at:string|null};
function PublicationsWorkspace({tab}:{tab:string}) {
  const type = tab==='Weekly editions'?'weekly':'daily';
  const [editions,setEditions]=useState<EditionRecord[]>([]);
  const [selected,setSelected]=useState<number|''>('');
  const [current,setCurrent]=useState<EditionRecord|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const load=async()=>{setLoading(true);try{const r=await fetch('/api/editions?edition_type='+type);if(!r.ok)throw new Error('Could not load editions');const rows:EditionRecord[]=await r.json();setEditions(rows);setSelected(old=>old&&rows.some(x=>x.id===old)?old:(rows[0]?.id??''));setError('');}catch(e){setError(e instanceof Error?e.message:'Request failed');}finally{setLoading(false);}};
  useEffect(()=>{void load();},[type]);
  useEffect(()=>{if(!selected){setCurrent(null);return;}let cancelled=false;void fetch('/api/editions/'+selected).then(async r=>{if(!r.ok)throw new Error('Could not load edition');return r.json();}).then(data=>{if(!cancelled)setCurrent(data);}).catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:'Request failed');});return()=>{cancelled=true;};},[selected]);
  const generate=async()=>{setBusy(true);setError('');setNotice('');try{const r=await fetch('/api/editions/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({edition_type:type})});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not generate edition');await load();setSelected(data.id);setNotice('Edition generated as a draft. Review it before publishing.');}catch(e){setError(e instanceof Error?e.message:'Generation failed');}finally{setBusy(false);}};
  const publish=async()=>{if(!current)return;if(!window.confirm('Publish this edition? Its snapshot will become immutable.'))return;setBusy(true);setError('');try{const r=await fetch('/api/editions/'+current.id+'/publish',{method:'POST'});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not publish edition');setCurrent(data);await load();setNotice('Edition published.');}catch(e){setError(e instanceof Error?e.message:'Publish failed');}finally{setBusy(false);}};
  const renderEntry=(item:EditionConflict,index:number)=><article className="edition-story" key={item.conflict_id}><div className="edition-rank">{String(index+1).padStart(2,'0')}</div><div className="edition-story-main"><h3>{item.title}</h3>{item.description&&<p>{item.description}</p>}<div className="edition-metrics"><b>{item.article_count} monitored articles</b><span>{item.outlet_count} outlets</span>{item.newsworthiness_score!==null&&<span>Newsworthiness {Math.round(item.newsworthiness_score)}/100</span>}</div>{item.assessment_rationale&&<small>Assessment: {item.assessment_rationale}</small>}{item.own_story&&<a href={item.own_story.url}>Our coverage: {item.own_story.headline} <ArrowUpRight size={12}/></a>}<details><summary>Original reporting ({item.articles.length})</summary>{item.articles.map(a=><p key={a.article_id}><a href={a.url} target="_blank" rel="noreferrer">{a.title} <ArrowUpRight size={11}/></a><small>{a.publisher} · {a.published_at?new Date(a.published_at).toLocaleString():'Date unavailable'}</small></p>)}</details></div></article>;
  return <section className="content source-page editions-workspace"><div className="heading"><div><div className="eyebrow">PUBLICATIONS <span>•</span> EDITION BUILDER</div><h1>{type==='daily'?'Daily editions':'Weekly editions'}</h1><p>Coverage summaries with original links, independent newsworthiness and your own published reporting.</p></div><button className="primary-action" disabled={busy} onClick={()=>void generate()}><Plus size={14}/> Generate {type==='daily'?'today’s':'this week’s'} edition</button></div>
    {error&&<div className="source-error"><span>{error}</span><button onClick={()=>setError('')}><X size={14}/></button></div>}{notice&&<div className="story-notice"><Check size={14}/>{notice}</div>}
    <div className="edition-toolbar"><label>Edition<select value={selected} onChange={e=>setSelected(e.target.value?Number(e.target.value):'')}><option value="">Choose an edition</option>{editions.map(e=><option key={e.id} value={e.id}>{e.title} · {e.status}</option>)}</select></label><span>{editions.length} saved editions</span><button onClick={()=>void load()}><RefreshCw size={13}/> Refresh</button></div>
    {loading?<div className="panel source-empty">Loading editions…</div>:!current?<div className="panel source-empty"><Newspaper size={25}/><b>No {type} editions yet</b><span>Generate an edition to snapshot monitored coverage for this period.</span></div>:<><div className="edition-headline"><div><span className={'story-status '+current.status}>{current.status}</span><h2>{current.title}</h2><p>{current.summary}</p></div>{current.status==='draft'&&<button className="primary-action" disabled={busy} onClick={()=>void publish()}><Check size={14}/> Publish edition</button>}</div><div className="source-summary edition-summary"><div><strong>{current.content.articles_in_period}</strong><span>Monitored articles</span></div><div><strong>{current.content.outlets_in_period}</strong><span>Outlets</span></div><div><strong>{current.content.conflicts_in_period}</strong><span>Conflicts covered</span></div><div><strong>{current.content.most_covered.length}</strong><span>Ranked stories</span></div></div><div className="panel edition-panel"><div className="panel-head"><div><h3>Most covered conflicts</h3><p>Ranked by collected article count, then outlet breadth.</p></div></div>{current.content.most_covered.length?current.content.most_covered.map(renderEntry):<p className="research-empty">No linked conflict articles were published during this period.</p>}</div><div className="panel edition-panel"><div className="panel-head"><div><h3>High newsworthiness, low monitored coverage</h3><p>Signals for further reporting — not an automatic judgement about media failure.</p></div></div>{current.content.underreported_signals.length?current.content.underreported_signals.map(renderEntry):<p className="research-empty">No conflicts met the current signal threshold (score ≥60 and no more than two monitored articles).</p>}</div><div className="edition-caveat"><ShieldAlert size={15}/><div><b>Read the numbers carefully</b><p>{current.content.coverage_note}</p><p>{current.content.newsworthiness_note}</p></div></div><div className="edition-footnote">Generated {new Date(current.generated_at).toLocaleString()} · Period ends {new Date(current.period_end).toLocaleString()} (exclusive){current.published_at?' · Published '+new Date(current.published_at).toLocaleString():''}</div></>}
  </section>;
}



function OperationsDashboard() {
  const [data,setData] = useState<any>(null);
  const [error,setError] = useState('');
  const [updated,setUpdated] = useState<Date|null>(null);
  const load = async () => {
    try {
      const response = await fetch('/api/operations/status');
      if (!response.ok) throw new Error('Could not load operational status');
      setData(await response.json());
      setError('');
      setUpdated(new Date());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Status request failed');
    }
  };
  useEffect(() => {
    void load();
    const timer = window.setInterval(() => void load(), 30000);
    return () => window.clearInterval(timer);
  }, []);
  const worker = data?.worker;
  const pipeline = data?.pipeline;
  const sources = data?.sources;
  const workerLabel = worker?.status === 'online' ? 'Worker online' : worker?.status === 'stale' ? 'Worker not responding' : 'Worker not yet seen';
  const cards = [
    ['Collected articles', pipeline?.articles ?? '—', 'Stored from monitored feeds'],
    ['Active conflicts', pipeline?.active_conflicts ?? '—', 'Currently being tracked'],
    ['Published stories', pipeline?.published_stories ?? '—', 'Available on the public newspaper'],
    ['Published editions', pipeline?.published_editions ?? '—', 'Daily and weekly editions'],
  ];
  return <section className="content operations-page">
    <div className="heading"><div><div className="eyebrow">SYSTEM OVERVIEW <span>•</span> OPERATIONS</div><h1>Good morning.</h1><p>A live view of collection, editorial throughput and background processing.</p></div><button className="pipeline"><Activity size={15}/> {workerLabel} <i className={worker?.status==='online'?'is-online':worker?.status==='stale'?'is-stale':''}/></button></div>
    {error&&<div className="notice"><ShieldAlert size={18}/><div><b>Could not refresh system status</b><p>{error}</p></div><button onClick={()=>void load()}>Retry</button></div>}
    <div className="section-head"><div><h2>Pipeline overview</h2><p>Counts reflect the current database, not total real-world media coverage.</p></div><span className="period">{updated?'UPDATED '+updated.toLocaleTimeString():'LOADING'}</span></div>
    <div className="metrics">{cards.map(([label,value,note])=><div className="metric" key={label}><div>{label}<Activity size={17}/></div><strong>{value}</strong><small>{note}</small></div>)}</div>
    <div className="panel pipeline-readiness">
      <div className="panel-head"><div><h3>Automatic article generation</h3><p>Readiness of the live news-to-editorial-draft pipeline</p></div><span className={'ops-indicator '+(data?.readiness?.status==='proven'?'online':data?.readiness?.status==='blocked'?'stale':'unknown')}/></div>
      <div className="ops-status-row"><div><b>{data?.readiness?.status==='proven'?'Article generation proven':data?.readiness?.status==='ready_for_first_draft'?'Ready for first AI draft':'Pipeline not ready'}</b><small>{data?.readiness?.article_generation_proven?'At least one AI-generated draft exists in this installation.':'The system has not yet proven the complete article-generation handoff.'}</small></div></div>
      <div className="ops-detail-grid">{Object.entries(data?.readiness?.checks||{}).map(([key,value])=><div key={key}><small>{key.replace(/_/g,' ')}</small><b>{value?'Ready':'Missing'}</b></div>)}</div>
      {data?.readiness?.blockers?.length>0&&<div className="ops-error"><b>Blocking requirements</b><p>{data.readiness.blockers.map((item:string)=>item.replace(/_/g,' ')).join(', ')}</p></div>}
      <small>{data?.readiness?.ai_generated_drafts??0} AI drafts · Last generated: {data?.readiness?.last_ai_draft_at?new Date(data.readiness.last_ai_draft_at).toLocaleString():'never'}</small>
      <p className="muted">{data?.readiness?.note||'Waiting for operational status.'}</p>
    </div>
    <div className="columns">
      <div className="panel"><div className="panel-head"><div><h3>Background worker</h3><p>Feed polling and scheduled edition generation</p></div><Activity size={16}/></div>
        <div className="ops-status-row"><span className={'ops-indicator '+(worker?.status||'unknown')}/><div><b>{workerLabel}</b><small>{worker?.last_seen_at?'Last heartbeat '+new Date(worker.last_seen_at).toLocaleString():'No heartbeat has been recorded yet.'}</small></div></div>
        <div className="ops-detail-grid"><div><small>Last successful cycle</small><b>{worker?.last_success_at?new Date(worker.last_success_at).toLocaleString():'—'}</b></div><div><small>Cycle duration</small><b>{worker?.cycle_duration_seconds!=null?worker.cycle_duration_seconds+' s':'—'}</b></div><div><small>Sources polled last cycle</small><b>{worker?.metrics?.sources_polled??'—'}</b></div><div><small>Editions generated last cycle</small><b>{worker?.metrics?.editions_generated??'—'}</b></div><div><small>Investigations run last cycle</small><b>{worker?.metrics?.investigations_processed??'—'}</b></div><div><small>Article drafts created last cycle</small><b>{worker?.metrics?.article_drafts_created??'—'}</b></div><div><small>Article drafts updated last cycle</small><b>{worker?.metrics?.article_drafts_updated??'—'}</b></div></div>
        {worker?.last_error&&<div className="ops-error"><b>Last worker error</b><p>{worker.last_error}</p></div>}
      </div>
      <div className="panel"><div className="panel-head"><div><h3>Feed health</h3><p>Configured sources and recent errors</p></div><Rss size={16}/></div>
        <div className="ops-detail-grid"><div><small>Total sources</small><b>{sources?.total??'—'}</b></div><div><small>Enabled</small><b>{sources?.enabled??'—'}</b></div><div><small>Enabled with errors</small><b>{sources?.enabled_with_errors??'—'}</b></div><div><small>Draft stories</small><b>{pipeline?.draft_stories??'—'}</b></div><div><small>AI-generated drafts</small><b>{pipeline?.ai_generated_drafts??'—'}</b></div><div><small>Stories in review</small><b>{pipeline?.stories_in_review??'—'}</b></div><div><small>Draft editions</small><b>{pipeline?.draft_editions??'—'}</b></div><div><small>Investigations queued</small><b>{data?.investigations?.queued??'—'}</b></div><div><small>Investigations failed</small><b>{data?.investigations?.failed??'—'}</b></div></div>
        <button className="ops-link" onClick={()=>window.dispatchEvent(new CustomEvent('daily-obstruction-navigate',{detail:{active:'Sources',sub:'Feed health'}}))}>Review feed health <ArrowUpRight size={14}/></button>
      </div>
    </div>
    <div className="panel ops-latest"><div className="panel-head"><div><h3>Latest edition generated</h3><p>Most recently generated publication snapshot</p></div><Newspaper size={16}/></div>{data?.latest_edition?<div className="ops-status-row"><div><b>{data.latest_edition.title}</b><small>{data.latest_edition.status.toUpperCase()} · {new Date(data.latest_edition.generated_at).toLocaleString()}</small></div></div>:<p className="empty-copy">No editions have been generated yet.</p>}</div>
    <footer>THE DAILY OBSTRUCTION <span>Independent perspective. Evidence before emphasis.</span><span>Operational status refreshes every 30 seconds.</span></footer>
  </section>;
}

function NationalEditionSettings() {
  const blank = {country_code:"SE",country_name:"Sweden",language_code:"sv-SE",title:"The Daily Obstruction",slug:"sweden",timezone:"Europe/Stockholm",institution_sources:[],enabled:true,is_default:false};
  const [rows,setRows] = useState<any[]>([]);
  const [form,setForm] = useState<any>(blank);
  const [selected,setSelected] = useState<number|null>(null);
  const [directory,setDirectory] = useState("");
  const [error,setError] = useState("");
  const [busy,setBusy] = useState(false);
  const load = async () => { const r=await fetch("/api/publication-editions"); if(!r.ok) throw new Error("Could not load editions"); const d=await r.json(); setRows(d); };
  useEffect(()=>{void load().catch(e=>setError(e.message));},[]);
  const choose=(p:any)=>{setSelected(p.id);setForm({...p});setDirectory((p.institution_sources||[]).map((x:any)=>[x.name,x.url,x.category||"government",x.notes||""].join(" | ")).join("\n"));};
  const save=async(e:FormEvent)=>{e.preventDefault();setBusy(true);setError("");try{const institution_sources=directory.split("\n").map(x=>x.trim()).filter(Boolean).map(x=>{const [name,url,category="government",notes=""]=x.split("|").map(v=>v.trim());return {name,url,category,notes};});const r=await fetch(selected?"/api/publication-editions/"+selected:"/api/publication-editions",{method:selected?"PATCH":"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...form,country_code:form.country_code.toUpperCase(),institution_sources})});const d=await r.json();if(!r.ok)throw new Error(d.detail||"Could not save edition");setSelected(d.id);await load();}catch(e){setError(e instanceof Error?e.message:"Save failed");}finally{setBusy(false);}};
  return <section className="content source-page"><div className="heading"><div><div className="eyebrow">PUBLICATION IDENTITY · NATIONAL EDITIONS</div><h1>National editions</h1><p>Configure several country editions, each with its own title, language and public-institution research directory.</p></div><button className="primary-action" onClick={()=>{setSelected(null);setForm({...blank});setDirectory("");}}>+ Add edition</button></div>
  {error&&<div className="source-error">{error}</div>}<div className="columns"><div className="panel"><div className="panel-head"><h3>Configured editions</h3></div>{rows.map(p=><button key={p.id} className="row-actions" onClick={()=>choose(p)}>{p.country_code} · {p.title} · {p.language_code}{p.is_default?" (default)":""}</button>)}</div>
  <form className="panel source-form" onSubmit={save}><div className="form-grid">
  <label>Country<input required value={form.country_name} onChange={e=>setForm({...form,country_name:e.target.value})}/></label>
  <label>Country code<input required maxLength={2} value={form.country_code} onChange={e=>setForm({...form,country_code:e.target.value})}/></label>
  <label>Language code<input required value={form.language_code} onChange={e=>setForm({...form,language_code:e.target.value})}/></label>
  <label>Paper title<input required value={form.title} onChange={e=>setForm({...form,title:e.target.value})}/></label>
  <label>URL slug<input required value={form.slug} onChange={e=>setForm({...form,slug:e.target.value})}/></label>
  <label>Timezone<input required value={form.timezone} onChange={e=>setForm({...form,timezone:e.target.value})}/></label></div>
  <label>Government and statistical institutions <span className="field-hint">One per line: Name | URL | category | notes</span><textarea rows={7} value={directory} onChange={e=>setDirectory(e.target.value)} placeholder={"National statistics office | https://… | statistics | Population, economy and labour\nParliament | https://… | legislation | Bills, votes and committees"}/></label>
  <label><input type="checkbox" checked={form.enabled} onChange={e=>setForm({...form,enabled:e.target.checked})}/> Enabled</label><label><input type="checkbox" checked={form.is_default} onChange={e=>setForm({...form,is_default:e.target.checked})}/> Default edition</label>
  <button className="primary-action" disabled={busy}>{busy?"Saving…":"Save national edition"}</button></form></div></section>;
}


export default function App() {
  if (window.location.pathname.startsWith('/paper')) return <PublicNewspaper />;
  const [active, setActive] = useState('Dashboard');
  const [sub, setSub] = useState('Overview');
  const [query, setQuery] = useState('');
  useEffect(()=>{const handler=()=>{setActive('Research');setSub('Research queue');};const navigate=(event:Event)=>{const detail=(event as CustomEvent).detail;setActive(detail.active);setSub(detail.sub);};window.addEventListener('daily-obstruction-open-research',handler);window.addEventListener('daily-obstruction-navigate',navigate);return()=>{window.removeEventListener('daily-obstruction-open-research',handler);window.removeEventListener('daily-obstruction-navigate',navigate);};},[]);
  const current = nav.find(item => item.label === active);
  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><div className="mark">DO</div><div><strong>The Daily<br/>Obstruction</strong><small>EDITORIAL INTELLIGENCE</small></div></div>
      <label className="section-label">WORKSPACE</label><div className="workspace"><i/> Editorial desk <ChevronDown size={14}/></div>
      <label className="section-label">MONITORING</label>
      {nav.slice(0,5).map(({label,icon:Icon}) => <button key={label} className={active===label?'nav-link chosen':'nav-link'} onClick={()=>{setActive(label);setSub(nav.find(n=>n.label===label)!.subs[0]);}}><Icon size={17}/>{label}{label==='Conflicts'&&<span className="count">—</span>}</button>)}
      <label className="section-label later">PUBLISHING</label>
      {nav.slice(5).map(({label,icon:Icon}) => <button key={label} className={active===label?'nav-link chosen':'nav-link'} onClick={()=>{setActive(label);setSub(nav.find(n=>n.label===label)!.subs[0]);}}><Icon size={17}/>{label}</button>)}
      <div className="sidebar-bottom">
        <button className="nav-link" onClick={()=>{setActive('Settings');setSub('General')}}><Settings2 size={17}/>Settings</button>
        <button className="nav-link"><CircleHelp size={17}/>Documentation</button>
        <div className="profile"><div className="avatar">ED</div><div><b>Editorial desk</b><small>Administrator</small></div><ChevronDown size={14}/></div>
      </div>
    </aside>
    <main>
      <header className="topbar"><div className="crumb">Workspace <span>/</span> {active} <span>/</span> <b>{sub}</b></div><div className="tools"><div className="search"><Search size={15}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search conflicts, sources..."/></div><span className="badge">DEVELOPMENT</span></div></header>
      <nav className="subnav">{(current?.subs??['General','Preferences']).map(item=><button key={item} className={sub===item?'current':''} onClick={()=>setSub(item)}>{item}</button>)}</nav>
      {active==='Sources'?(sub==='Filtering rules'?<FilteringRules/>:<SourceManager tab={sub}/>):active==='Monitoring'?<MonitoringWorkspace tab={sub}/>:active==='Conflicts'?<ConflictWorkspace tab={sub}/>:active==='Research'?(sub==='AI investigations'?<InvestigationWorkspace/>:<ResearchWorkspace/>):active==='Editorial'?(sub==='Story drafts'||sub==='Review queue'?<StoryWorkspace tab={sub}/>:<EditorialWorkspace/>):active==='Publications'?<PublicationsWorkspace tab={sub}/>:active==='Dashboard'?<OperationsDashboard/>:active==='Settings'?<NationalEditionSettings/>:<section className="content">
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
