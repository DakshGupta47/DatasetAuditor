import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  FluentProvider, webLightTheme, webDarkTheme, Button, Badge, Field, Input, Select, Textarea,
  Checkbox, TabList, Tab, Spinner, MessageBar, MessageBarBody, MessageBarTitle, Tooltip,
  Accordion, AccordionItem, AccordionHeader, AccordionPanel
} from '@fluentui/react-components';
import {
  DataHistogram24Regular, DocumentTable24Regular, ArrowUpload24Regular, ArrowDownload24Regular,
  Database24Regular, ShieldCheckmark24Regular, Warning24Regular, CheckmarkCircle24Regular,
  Clock24Regular, Settings24Regular, Sparkle24Regular, Play24Filled, ArrowSync24Regular,
  WeatherMoon24Regular, WeatherSunny24Regular, FolderOpen24Regular, Search24Regular,
  Open24Regular, Dismiss24Regular
} from '@fluentui/react-icons';
import sample from './sample.json';
import './styles.css';

const hosted = import.meta.env.MODE === "hosted";
const labels = { rules:'Statistical checks', single:'Single local model', multi:'Multi-model audit' };
const modes = [
  ['rules', 'Rule-based', 'All applicable checks, no LLM'],
  ['single', 'Single model', 'One model plans and interprets'],
  ['multi', 'Multi-model', 'Separate planner and analyst']
];
const fmt = n => Number(n ?? 0).toLocaleString();
const human = value => String(value ?? '').replaceAll('_',' ');
const color = severity => ({high:'danger',medium:'warning',low:'informative'}[severity] || 'subtle');
function save(name, data, mime) {
  const url = URL.createObjectURL(new Blob([data], {type:mime}));
  const a = document.createElement('a'); a.href=url; a.download=name; a.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function request(path, form) {
  const response = await fetch('/api/'+path, form ? {method:'POST',headers:{'X-Auditor-Client':'react'},body:form} : {});
  if (!response.ok) {
    let msg = `API returned ${response.status}. Is the local Python bridge running?`;
    try { const err = await response.json(); msg = typeof err.detail==='string' ? err.detail : JSON.stringify(err.detail || err); } catch {}
    throw new Error(msg);
  }
  try { return await response.json(); } catch { throw new Error('Start the local Python API before running an audit.'); }
}
function Table({rows, columns}) {
  if (!rows?.length) return <div className="empty small">No rows to display.</div>;
  const keys=columns || Object.keys(rows[0]);
  return <div className="table-scroll"><table><thead><tr>{keys.map(k=><th key={k}>{human(k)}</th>)}</tr></thead>
    <tbody>{rows.map((row,i)=><tr key={i}>{keys.map(k=><td key={k} title={String(row[k]??'')}>{row[k]===null||row[k]===undefined?<span className="muted">—</span>:typeof row[k]==='object'?JSON.stringify(row[k]):String(row[k])}</td>)}</tr>)}</tbody></table></div>;
}
function Metric({label,value,icon: Icon,accent}) {
  return <div className="metric"><div className="metric-top"><span>{label}</span><span className={'metric-icon '+(accent||'')}><Icon/></span></div><strong>{value}</strong></div>;
}
function Bars({values, percent=false, maxRows=10}) {
  const data=values.slice(0,maxRows); const max=percent?100:Math.max(1,...data.map(d=>d[1]));
  return <div className="bars">{data.length===0?<div className="empty small">No data available.</div>:data.map(([name,value])=>
    <div className="bar-row" key={name}><span title={name}>{name}</span><div className="track"><div style={{width:`${Math.min(100,value/max*100)}%`}} className={percent&&value>20?'bar warn':'bar'}/></div><strong>{percent?`${Number(value).toFixed(1)}%`:fmt(value)}</strong></div>)}</div>;
}
function App(){
  const [dark,setDark]=useState(false);
  const [health,setHealth]=useState(null);
  const [dataset,setDataset]=useState(sample.dataset);
  const [isSample,setIsSample]=useState(true);
  const [file,setFile]=useState(null);
  const [holdout,setHoldout]=useState(null);
  const [bundle,setBundle]=useState(sample);
  const [snapshot,setSnapshot]=useState(true);
  const [settings,setSettings]=useState({mode:'rules',target:'churn',task:'auto',context:'',planner:'qwen3.5:4b',analyst:'qwen3.5:9b',coder:'qwen3-coder:30b',useCoder:false});
  const [busy,setBusy]=useState('');
  const [error,setError]=useState('');
  const [tab,setTab]=useState('overview');
  const [query,setQuery]=useState('');
  const [severity,setSeverity]=useState('all');
  const [check,setCheck]=useState('all');
  const [previewOpen,setPreviewOpen]=useState(false);
  const [nav,setNav]=useState('audit');
  const [stale,setStale]=useState(false);
  const fileInput=useRef(null), holdInput=useRef(null), configRef=useRef(null);
  async function refresh(){try{setHealth(await request('health'));}catch{setHealth({online:false,ollama:false,models:[]});}}
  useEffect(()=>{refresh()},[]);
  const change=(key,value)=>{setSettings(s=>({...s,[key]:value}));setStale(true)};
  function useSample(){
    setError('');setFile(null);setHoldout(null);setIsSample(true);setDataset(sample.dataset);setBundle(sample);setSnapshot(true);setStale(settings.mode!=='rules'||settings.task!=='auto'||!!settings.context);setSettings(s=>({...s,target:'churn'}));setTab('overview');setNav('audit');
  }
  async function upload(chosen){
    if(!chosen)return;
    setBusy('Reading dataset');setError('');
    try{
      const data=new FormData();data.append('file',chosen);const result=await request('inspect',data);
      setFile(chosen);setIsSample(false);setDataset(result);setBundle(null);setSnapshot(false);setSettings(s=>({...s,target:''}));setStale(false);setTab('overview');setNav('audit');
    }catch(e){setError(e.message)}finally{setBusy('')}
  }
  async function run(){
    setError('');setBusy('Running audit');setNav('audit');
    try{
      const form=new FormData();form.append('sample',String(isSample));
      if(!isSample&&file)form.append('file',file);
      if(holdout)form.append('holdout',holdout);
      for(const k of ['mode','target','task','context','planner','analyst'])form.append(k,settings[k]);
      form.append('coder',settings.useCoder&&settings.mode!=='rules'?settings.coder:'');
      const result=await request('audit',form);setBundle(result);setSnapshot(false);setStale(false);setSeverity('all');setCheck('all');setQuery('');setTab('overview');
    }catch(e){setError(e.message)}finally{setBusy('')}
  }
  const report=bundle?.report, findings=report?.findings||[], profiles=report?.profile?.column_profiles||[];
  const high=findings.filter(f=>f.severity==='high').length;
  const covered=Object.values(report?.checks||{}).filter(v=>v==='completed').length;
  const filtered=findings.filter(f=>(severity==='all'||f.severity===severity)&&(check==='all'||f.check===check)&&(`${f.title} ${f.id} ${f.columns.join(' ')} ${f.evidence}`).toLowerCase().includes(query.toLowerCase())).sort((a,b)=>['high','medium','low'].indexOf(a.severity)-['high','medium','low'].indexOf(b.severity));
  const exportReport=(kind)=>{if(!bundle)return;if(kind==='json')save('audit_report.json',JSON.stringify(report,null,2),'application/json');else if(kind==='md')save('audit_report.md',bundle.markdown,'text/markdown');else save('findings.csv',bundle.csv,'text/csv')};
  const go=(page)=>{setNav(page);if(page==='settings'){configRef.current?.scrollIntoView({behavior:'smooth',block:'start'});}else{setTab(page==='findings'?'findings':page==='execution'?'execution':'overview');window.scrollTo({top:0,behavior:'smooth'});}};
  return <FluentProvider theme={dark?webDarkTheme:webLightTheme} className={'app '+(dark?'dark':'')}>
    <aside className="sidebar">
      <div className="brand"><span className="logo"><DataHistogram24Regular/></span><div><b>Data Auditor</b><small>{hosted ? "Hosted workspace" : "Local workspace"}</small></div></div>
      <nav aria-label="Workspace">
        {[['audit','Audit workspace',Database24Regular],['findings','Findings',Warning24Regular],['execution','Execution log',Clock24Regular],['settings','Configuration',Settings24Regular]].map(([id,name,Icon])=><button key={id} className={'nav-item '+(nav===id?'active':'')} onClick={()=>go(id)}><Icon/><span>{name}</span></button>)}
      </nav>
      <div className="side-bottom"><div className="privacy"><ShieldCheckmark24Regular/><div><strong>{hosted ? "Hosted processing" : "Local by design"}</strong><small>{hosted ? "Uploaded datasets are processed on the server." : "Data processed on your machine."}</small></div></div><Button appearance="subtle" icon={dark?<WeatherSunny24Regular/>:<WeatherMoon24Regular/>} onClick={()=>setDark(!dark)}>{dark?'Light mode':'Dark mode'}</Button></div>
    </aside>
    <main className="main">
      <header className="topbar"><span className="crumb">Workspace <span>/</span> Dataset audit</span><div className="status"><span className={'dot '+(health?.online?'online':'')}/>{health===null?'Connecting…':health.online?'Python API connected':'API offline'}<Tooltip content="Refresh connection and models" relationship="label"><Button appearance="subtle" size="small" icon={<ArrowSync24Regular/>} onClick={refresh}/></Tooltip></div></header>
      <div className="content">
        <div className="heading"><div><h1>Dataset audit</h1><p>Inspect data quality, investigate risks, and review evidence before training.</p></div><Button appearance="secondary" icon={<ArrowDownload24Regular/>} disabled={!bundle} onClick={()=>exportReport('json')}>Export report</Button></div>
        {error&&<MessageBar intent="error"><MessageBarBody><MessageBarTitle>Request failed</MessageBarTitle>{error}</MessageBarBody></MessageBar>}
        <div className="layout">
          <section className="workspace">
            <div className="panel dataset-panel"><div className="panel-title"><div className="section-icon"><DocumentTable24Regular/></div><div><h2>Training dataset</h2><p>CSV or Excel workbook · up to 100 MB</p></div></div>
              <div className="file-card"><div className="file-icon"><DocumentTable24Regular/></div><div className="file-info"><strong>{dataset.name}</strong><span>{isSample?'Synthetic demonstration data':'Uploaded dataset'} · {fmt(dataset.rows)} rows</span></div><Badge appearance="tint" color={isSample?'informative':'success'}>{isSample?'Sample':'Loaded'}</Badge></div>
              <input hidden type="file" accept=".csv,.xlsx" ref={fileInput} onChange={e=>{upload(e.target.files?.[0]);e.target.value=''}}/>
              <div className="action-row"><Button icon={<ArrowUpload24Regular/>} onClick={()=>fileInput.current.click()} disabled={!!busy}>Upload dataset</Button><Button appearance="subtle" onClick={useSample} disabled={!!busy}>Use sample</Button><Button appearance="subtle" icon={<Open24Regular/>} onClick={()=>setPreviewOpen(!previewOpen)}>{previewOpen?'Hide preview':'Preview rows'}</Button></div>
              {previewOpen&&<div className="dataset-preview"><Table rows={dataset.preview} columns={dataset.columns}/><small className="muted">First 30 rows</small></div>}
            </div>
            <div className="metrics"><Metric label="Rows" value={fmt(dataset.rows)} icon={Database24Regular}/><Metric label="Columns" value={fmt(dataset.columns.length)} icon={DocumentTable24Regular}/><Metric label="Missing cells" value={fmt(dataset.missing_cells)} icon={Warning24Regular} accent="amber"/></div>
            <div className="result-heading"><h2>Audit results</h2>{bundle&&<Badge appearance="tint" color={snapshot?'subtle':stale?'warning':'success'}>{snapshot?'Saved sample report':stale?'Previous run · settings changed':'Completed'}</Badge>}</div>
            {report?<><div className="metrics results-metrics"><Metric label="Findings" value={fmt(findings.length)} icon={DataHistogram24Regular}/><Metric label="High severity" value={high} icon={Warning24Regular} accent="red"/><Metric label="Checks completed" value={covered} icon={CheckmarkCircle24Regular} accent="green"/><Metric label="Elapsed" value={`${report.elapsed_seconds}s`} icon={Clock24Regular}/></div>
              {report.warnings?.map((w,i)=><MessageBar key={i} intent="warning"><MessageBarBody>{w}</MessageBarBody></MessageBar>)}
              <div className="panel results-panel">
                <TabList selectedValue={tab} onTabSelect={(_,d)=>setTab(d.value)}><Tab value="overview">Overview</Tab><Tab value="findings">Findings ({findings.length})</Tab><Tab value="ai">AI interpretation</Tab><Tab value="execution">Execution & exports</Tab></TabList>
                {tab==='overview'&&<div className="tab-body"><div className="chart-grid"><div className="chart-block"><h3>Missingness by column</h3><p>Percentage of missing values</p><Bars values={[...profiles].sort((a,b)=>b.missing_pct-a.missing_pct).map(p=>[p.name,p.missing_pct])} percent/></div><div className="chart-block"><h3>Target distribution</h3><p>Observed class counts</p><Bars values={Object.entries(report.details?.class_distribution||{})}/><div className="summary-box"><ShieldCheckmark24Regular/><span>Found risks are candidates for review. A completed check does not certify data quality.</span></div></div></div><h3 className="table-title">Column profile</h3><Table rows={profiles}/></div>}
                {tab==='findings'&&<div className="tab-body"><div className="filters"><Input placeholder="Search findings" value={query} contentBefore={<Search24Regular/>} onChange={(_,d)=>setQuery(d.value)} aria-label="Search findings"/><Select value={severity} onChange={(_,d)=>setSeverity(d.value)} aria-label="Severity"><option value="all">All severities</option>{['high','medium','low'].map(s=><option key={s} value={s}>{s}</option>)}</Select><Select value={check} onChange={(_,d)=>setCheck(d.value)} aria-label="Check"><option value="all">All checks</option>{[...new Set(findings.map(f=>f.check))].map(c=><option key={c} value={c}>{human(c)}</option>)}</Select></div><Accordion multiple collapsible>{filtered.map(f=><AccordionItem key={f.id} value={f.id}><AccordionHeader><div className="finding-title"><Badge color={color(f.severity)} appearance="tint">{f.severity}</Badge><span><strong>{f.title}</strong><small>{f.id} · {f.columns.join(', ')||'Dataset'}</small></span></div></AccordionHeader><AccordionPanel><div className="finding-body"><b>Evidence</b><p>{f.evidence}</p><b>Recommendation</b><p>{f.recommendation}</p><pre>{JSON.stringify(f.metrics,null,2)}</pre></div></AccordionPanel></AccordionItem>)}</Accordion>{!filtered.length&&<div className="empty">No findings match these filters.</div>}{report.details?.label_candidates?.length>0&&<><h3 className="table-title">Possible label anomalies</h3><Table rows={report.details.label_candidates}/></>}</div>}
                {tab==='ai'&&<div className="tab-body"><h3>Model interpretation</h3>{report.model_analysis?<><Badge appearance="tint">{report.model_analysis.model}</Badge><p className="prose">{report.model_analysis.summary}</p>{report.model_analysis.interpretations.map((i,index)=><div className="interpret" key={index}><b>{i.id}</b><p>{i.comment}</p></div>)}</>:<div className="empty"><Sparkle24Regular/><strong>No AI interpretation for this run</strong><span>Select Single model or Multi-model and run the audit with Ollama.</span></div>}{report.contextual_hypotheses?.map((h,i)=><div className="interpret" key={i}><Badge color="warning" appearance="tint">Unverified hypothesis</Badge><h3>{h.column}</h3><p>{h.reason}</p><p>{h.question}</p><pre>{JSON.stringify(h.computed_evidence,null,2)}</pre></div>)}{report.preprocessing_template&&<div className="interpret"><h3>Review-only preprocessing code</h3><p>Inspect before use. This code is generated and never executed by the auditor.</p><pre>{report.preprocessing_template.code}</pre><Button icon={<ArrowDownload24Regular/>} onClick={()=>save('preprocessing_review.txt',report.preprocessing_template.code,'text/plain')}>Download code</Button></div>}</div>}
                {tab==='execution'&&<div className="tab-body"><h3>Check coverage</h3><div className="checks">{Object.entries(report.checks).map(([name,status])=><div key={name}><span>{human(name)}</span><Badge appearance="tint" color={status==='completed'?'success':status.startsWith('failed')?'danger':'subtle'}>{status}</Badge></div>)}</div><h3 className="table-title">Execution trace</h3><p className="muted">Successful model calls: {report.model_seconds} s</p><pre>{JSON.stringify(report.trace,null,2)}</pre><h3>Export report</h3><div className="action-row">{[['json','JSON'],['md','Markdown'],['csv','Findings CSV']].map(([id,name])=><Button key={id} icon={<ArrowDownload24Regular/>} onClick={()=>exportReport(id)}>{name}</Button>)}</div></div>}
              </div></>:<div className="panel empty"><DataHistogram24Regular/><strong>Ready to investigate</strong><span>Choose audit settings and run to see findings and evidence.</span></div>}
          </section>
          <aside className="config panel" ref={configRef}><div className="panel-title"><div className="section-icon"><Settings24Regular/></div><div><h2>Configuration</h2><p>Choose how the audit runs.</p></div></div>
            <fieldset disabled={!!busy}><legend>Audit mode</legend><div className="mode-list">{modes.filter(([value])=>!hosted || value==="rules").map(([value,name,desc])=><label key={value} className={'mode '+(settings.mode===value?'selected':'')}><input type="radio" name="mode" checked={settings.mode===value} onChange={()=>change('mode',value)}/><span><b>{name}</b><small>{desc}</small></span>{value!=='rules'&&<Sparkle24Regular/>}</label>)}</div>
            {settings.mode!=='rules'&&<div className="fields">{settings.mode==='multi'&&<Field label="Planner model"><Input value={settings.planner} onChange={(_,d)=>change('planner',d.value)} list="models"/></Field>}<Field label={settings.mode==='single'?'Local model':'Analyst model'}><Input value={settings.analyst} onChange={(_,d)=>change('analyst',d.value)} list="models"/></Field><datalist id="models">{health?.models?.map(m=><option key={m} value={m}/>)}</datalist><Checkbox label="Generate review-only preprocessing code" checked={settings.useCoder} onChange={(_,d)=>change('useCoder',d.checked===true)}/>{settings.useCoder&&<Field label="Coding model"><Input value={settings.coder} onChange={(_,d)=>change('coder',d.value)} list="models"/></Field>}<small className="muted">{health?.ollama?'Ollama connected.':'Ollama unavailable or not checked.'}</small></div>}
            <div className="config-divider"/>
            <div className="fields"><Field label="Target column"><Select value={settings.target} onChange={(_,d)=>change('target',d.value)}><option value="">No target (unsupervised)</option>{dataset.columns.map(c=><option key={c}>{c}</option>)}</Select></Field><Field label="Target type"><Select value={settings.task} disabled={!settings.target} onChange={(_,d)=>change('task',d.value)}><option value="auto">Auto-detect</option><option value="classification">Classification</option><option value="regression">Regression</option></Select></Field><Field label="Prediction context (optional)"><Textarea resize="vertical" rows={3} placeholder="What information is available at prediction time?" value={settings.context} maxLength={1500} onChange={(_,d)=>change('context',d.value)}/></Field><Field label="Held-out dataset (optional)"><div className="holdout-row"><input hidden type="file" accept=".csv,.xlsx" ref={holdInput} onChange={e=>{setHoldout(e.target.files?.[0]||null);setStale(true);e.target.value=''}}/><Button icon={<FolderOpen24Regular/>} onClick={()=>holdInput.current.click()}>{holdout?'Replace file':'Choose file'}</Button>{holdout&&<Button appearance="subtle" icon={<Dismiss24Regular/>} aria-label="Remove held-out dataset" onClick={()=>{setHoldout(null);setStale(true)}}/>}</div>{holdout&&<small className="muted break">{holdout.name}</small>}</Field></div></fieldset>
            <Button className="run" size="large" appearance="primary" icon={busy?<Spinner size="tiny"/>:<Play24Filled/>} disabled={!!busy} onClick={run}>{busy||'Run audit'}</Button><small className="muted run-caption">{labels[settings.mode]} · runs on this computer</small>
          </aside>
        </div>
      </div>
    </main>
  </FluentProvider>
}
createRoot(document.getElementById('root')).render(<App/>);
