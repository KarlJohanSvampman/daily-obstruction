import { useEffect, useState, type FormEvent } from 'react';
import { Activity, ArrowDownRight, ArrowUpRight, BarChart3, BookOpen, Check, ChevronDown, CircleHelp, FileText, Globe2, LayoutDashboard, Newspaper, Plus, RefreshCw, Rss, Search, Settings2, ShieldAlert, Sparkles, Trash2, TrendingUp, Users, Waves, X } from 'lucide-react';

type Source = { id:number; name:string; feed_url:string; publisher:string|null; language:string; category:string|null; enabled:boolean; polling_interval_minutes:number; last_fetched_at:string|null; last_success_at:string|null; last_error:string|null; created_at:string };
type Article = { id:number; title:string; url:string; summary:string|null; published_at:string|null; author:string|null };
const nav = [
  { label: 'Dashboard', icon: LayoutDashboard, subs: ['Overview', 'Pipeline activity'] },
  { label: 'Sources', icon: Rss, subs: ['All sources', 'Feed health', 'Filtering rules'] },
  { label: 'Conflicts', icon: ShieldAlert, subs: ['All conflicts', 'Attention discrepancy', 'Underreported'] },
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

export default function App() {
  const [active, setActive] = useState('Dashboard');
  const [sub, setSub] = useState('Overview');
  const [query, setQuery] = useState('');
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
      {active==='Sources'?<SourceManager tab={sub}/>:<section className="content">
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
