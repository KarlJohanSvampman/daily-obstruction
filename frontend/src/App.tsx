import { useState } from 'react';
import { Activity, ArrowDownRight, ArrowUpRight, BarChart3, BookOpen, ChevronDown, CircleHelp, FileText, Globe2, LayoutDashboard, Newspaper, Rss, Search, Settings2, ShieldAlert, Sparkles, TrendingUp, Users, Waves } from 'lucide-react';

const nav = [
  { label: 'Dashboard', icon: LayoutDashboard, subs: ['Overview', 'Pipeline activity'] },
  { label: 'Sources', icon: Rss, subs: ['All sources', 'Feed health', 'Filtering rules'] },
  { label: 'Conflicts', icon: ShieldAlert, subs: ['All conflicts', 'Attention discrepancy', 'Underreported'] },
  { label: 'Research', icon: Globe2, subs: ['Research queue', 'Statistics', 'Historical context'] },
  { label: 'Editorial', icon: FileText, subs: ['Review queue', 'Assessments', 'Instructions'] },
  { label: 'Publications', icon: Newspaper, subs: ['Articles', 'Daily editions', 'Weekly editions'] },
];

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
      <section className="content">
        <div className="heading"><div><div className="eyebrow">MONDAY, DECEMBER 14, 2026 <span>•</span> EDITORIAL DESK</div><h1>{active==='Dashboard'?'Good evening.':active}</h1><p>{active==='Dashboard'?'A clear view of what is being reported, what matters, and what deserves a closer look.':`Manage ${active.toLowerCase()} across The Daily Obstruction.`}</p></div><button className="pipeline"><Activity size={15}/> Pipeline status <i/> Initialising</button></div>
        <div className="notice"><Sparkles size={18}/><div><b>Your editorial intelligence workspace</b><p>The foundation is being configured. Connect news sources and build the conflict-monitoring pipeline in upcoming milestones.</p></div><button onClick={()=>{setActive('Sources');setSub('All sources')}}>Explore sources <ArrowUpRight size={14}/></button></div>
        <div className="section-head"><div><h2>Monitoring overview</h2><p>Live metrics will appear as ingestion and analysis are enabled.</p></div><span className="period">TODAY <ChevronDown size={13}/></span></div>
        <div className="metrics">{[[Rss,'Articles collected','Awaiting feed setup'],[ShieldAlert,'Active conflicts','Conflict detection not enabled'],[TrendingUp,'Media attention','Coverage tracking pending'],[BarChart3,'Editorial opportunities','Scoring not configured']].map(([Icon,label,note]:any)=><div className="metric" key={label}><div>{label}<Icon size={17}/></div><strong>—</strong><small>{note}</small></div>)}</div>
        <div className="columns">
          <div className="panel"><div className="panel-head"><div><h3>Editorial opportunities</h3><p>Conflicts surfaced by the monitoring pipeline</p></div><button>View all <ArrowUpRight size={14}/></button></div><div className="empty"><div><Waves size={22}/></div><b>Nothing to assess yet</b><p>Once sources are connected, detected conflicts and their attention discrepancy will appear here.</p></div></div>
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
        <footer>THE DAILY OBSTRUCTION <span>Independent perspective. Evidence before emphasis.</span><span>v0.1 · M1 FOUNDATION</span></footer>
      </section>
    </main>
  </div>;
}
