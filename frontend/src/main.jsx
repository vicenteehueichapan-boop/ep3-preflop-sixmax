import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';

const positions=['UTG','HJ','CO','BTN','SB','BB'];
const suits={s:'♠',h:'♥',d:'♦',c:'♣'};
const ranks='AKQJT98765432'.split('');
const words={raise:'Subir',call:'Pagar',fold:'Retirarse'};
function Card({code,small=false,onClick,selected=false,disabled=false}){
 const red=code && ['h','d'].includes(code[1]);
 const body=code?<><b>{code[0]}</b><span>{suits[code[1]]}</span></>:<span className="card-back">♠</span>;
 const cls=`card ${small?'small':''} ${red?'red':''} ${!code?'hidden-card':''} ${selected?'selected':''}`;
 return onClick?<button className={cls} onClick={onClick} disabled={disabled} aria-label={code?`${code[0]} de ${code[1]==='s'?'picas':code[1]==='h'?'corazones':code[1]==='d'?'diamantes':'tréboles'}`:'Carta sin elegir'} aria-pressed={selected}>{body}</button>:<div className={cls}>{body}</div>;
}
const scenarioLabels={open_UTG:'Apertura UTG',open_HJ:'Apertura HJ',open_CO:'Apertura CO',open_BTN:'Apertura BTN',open_SB:'Apertura SB',bb_vs_btn:'BB frente a BTN'};
const pct=v=>v==null?'—':`${Math.round(v*100)}%`;
// Vista del entrenador: login con cuenta propia; el token vive solo en memoria (no en localStorage).
function CoachPanel(){
 const [token,setToken]=useState('');const [summary,setSummary]=useState(null);
 const [error,setError]=useState('');const [busy,setBusy]=useState(false);
 async function load(bearer){
   const res=await fetch('/v1/coach/summary',{headers:{Authorization:`Bearer ${bearer}`}});
   if(res.status===403)throw new Error('Esta cuenta no tiene rol de entrenador.');
   if(!res.ok)throw new Error('No se pudo cargar el resumen. Inicia sesión nuevamente.');
   setSummary(await res.json());
 }
 async function login(e){
   e.preventDefault();setBusy(true);setError('');
   const form=new FormData(e.currentTarget);
   try{
     const res=await fetch('/v1/auth/token',{method:'POST',body:new URLSearchParams({username:form.get('username'),password:form.get('password')})});
     if(!res.ok)throw new Error(res.status===429?'Demasiados intentos. Espera un minuto.':'Usuario o clave incorrectos.');
     const data=await res.json();setToken(data.access_token);await load(data.access_token);
   }catch(err){setError(err.message);setToken('');}finally{setBusy(false);}
 }
 async function refresh(){setBusy(true);setError('');try{await load(token);}catch(err){setError(err.message);}finally{setBusy(false);}}
 if(!token||!summary)return <main className="history-page"><section className="history-section coach-login"><p className="eyebrow">ACCESO RESTRINGIDO · ROL ENTRENADOR</p><h2>Panel del entrenador</h2><p>Concordancia de los alumnos con la política de la academia, por situación, y manos donde más se equivocan.</p><form onSubmit={login}><label>Usuario<input name="username" autoComplete="username" required defaultValue="entrenador"/></label><label>Clave<input name="password" type="password" autoComplete="current-password" required/></label>{error&&<p role="alert" className="error">{error}</p>}<button className="primary" disabled={busy}>{busy?'Verificando…':'Ingresar'}</button></form></section></main>;
 return <main className="history-page"><div className="stat-grid"><div><span>Análisis de alumnos</span><b>{summary.analyses}</b></div><div><span>Alumnos activos</span><b>{summary.students}</b></div><div><span>Concordancia global</span><b>{pct(summary.agreement)}</b></div><div><span>Rol de la sesión</span><b className="small-value">Entrenador</b></div></div>
 <section className="history-section"><div className="history-heading"><div><p className="eyebrow">DÓNDE REFORZAR</p><h2>Concordancia por situación</h2></div><button className="secondary" onClick={refresh} disabled={busy}>Actualizar</button></div>{error&&<p role="alert" className="error">{error}</p>}
 <div className="history-table"><table><thead><tr><th>Situación</th><th>Análisis</th><th>Concordancia</th></tr></thead><tbody>{summary.by_scenario.map(r=><tr key={r.scenario}><td><b>{scenarioLabels[r.scenario]||r.scenario}</b></td><td>{r.analyses}</td><td>{pct(r.agreement)}</td></tr>)}</tbody></table></div>
 <div className="history-heading"><div><p className="eyebrow">MANOS CON MÁS DISCREPANCIAS</p><h2>Revisar en la próxima clase</h2></div></div>
 {summary.top_mismatches.length?<div className="history-table"><table><thead><tr><th>Mano</th><th>Situación</th><th>Veces</th></tr></thead><tbody>{summary.top_mismatches.map(r=><tr key={r.scenario+r.hand}><td><b>{r.hand}</b></td><td>{scenarioLabels[r.scenario]||r.scenario}</td><td>{r.count}</td></tr>)}</tbody></table></div>:<p>Sin discrepancias registradas: el modelo coincide con la política en todos los análisis.</p>}</section></main>;
}
function App(){
 const [catalog,setCatalog]=useState(null);const [scenario,setScenario]=useState('open_BTN');
 const [cards,setCards]=useState([]);const [step,setStep]=useState(0);const [result,setResult]=useState(null);
 const [dashboard,setDashboard]=useState(null);const [page,setPage]=useState('table');const [busy,setBusy]=useState(false);
 const [error,setError]=useState('');const [compare,setCompare]=useState(null);const [showCards,setShowCards]=useState(true);
 async function startSession(){
   const res=await fetch('/v1/demo/session',{method:'POST',credentials:'same-origin'});
   if(!res.ok)throw new Error('No pudimos preparar la mesa. Intenta nuevamente en un momento.');
 }
 async function api(path,options={},retry=true){
   const res=await fetch(path,{...options,credentials:'same-origin',headers:{'Content-Type':'application/json',...options.headers}});
   if(res.status===401&&retry){await startSession();return api(path,options,false);}
   // Nginx devuelve HTML (502/504) si la API o SageMaker no están disponibles.
   const data=await res.json().catch(()=>null);
   if(!res.ok)throw new Error(typeof data?.detail==='string'?data.detail:res.status>=500?'El servicio no está disponible en este momento. Intenta nuevamente.':'Revisa las cartas y la secuencia de acciones.');
   if(data===null)throw new Error('Respuesta inesperada del servidor.');return data;
 }
 async function refresh(){setDashboard(await api('/v1/dashboard'));}
 async function prepare(){
   setError('');setBusy(true);
   try{await startSession();const [cat,stats]=await Promise.all([api('/v1/catalog'),api('/v1/dashboard')]);setCatalog(cat);setDashboard(stats);}
   catch(e){setError(e.message);}finally{setBusy(false);}
 }
 useEffect(()=>{sessionStorage.removeItem('preflop_token');prepare();},[]);
 useEffect(()=>{setStep(0);setResult(null);setCompare(null);setError('');},[scenario]);
 const node=catalog?.scenarios.find(s=>s.id===scenario);
 const actions=node?.actions||[];const ready=step===actions.length;
 const visibleActions=actions.slice(0,step);
 const pot=1.5+visibleActions.reduce((n,a)=>n+(a.action==='raise'?a.raise_to_bb:0),0);
 function pick(code){setResult(null);setCompare(null);setError('');setCards(old=>old.includes(code)?old.filter(c=>c!==code):old.length<2?[...old,code]:[old[1],code]);}
 async function analyze(){setBusy(true);setError('');setCompare(null);try{const data=await api('/v1/analyses',{method:'POST',body:JSON.stringify({scenario,cards,actions})});setResult(data);await refresh();setShowCards(false);}catch(e){setError(e.message);}finally{setBusy(false);}}
 async function comparisons(){setBusy(true);setError('');try{setCompare(await api(`/v1/comparison?card1=${cards[0]}&card2=${cards[1]}`));}catch(e){setError(e.message);}finally{setBusy(false);}}
 function reset(){setCards([]);setStep(0);setResult(null);setCompare(null);setError('');setShowCards(true);}
 return <div className="app-shell">
 <header className="topbar"><a href="#" className="brand" onClick={e=>{e.preventDefault();setPage('table');}}><span className="brand-mark">♠</span><span>PREFLOP<span className="brand-sub">SIX MAX</span></span></a><nav aria-label="Navegación principal"><button className={page==='table'?'active':''} onClick={()=>setPage('table')}>Mesa de estudio</button><button className={page==='history'?'active':''} onClick={()=>{setPage('history');if(catalog)refresh().catch(e=>setError(e.message));}}>Historial y métricas</button><button className={page==='coach'?'active':''} onClick={()=>setPage('coach')}>Panel entrenador</button></nav><div className="header-right"><span className="edition">PROYECTO ACADÉMICO · EP3</span></div></header>
 {!catalog?<main className="loading" role="status">{error?<><p role="alert">{error}</p><button className="secondary" onClick={prepare} disabled={busy}>Volver a intentar</button></>:'Preparando tu mesa…'}</main>:<>
 <div className="context-bar"><div><span className="eyebrow">ENTRENAMIENTO PREFLOP</span><h1>{page==='table'?'Tu mesa de estudio':page==='coach'?'Seguimiento de la academia':'Tu recorrido de aprendizaje'}</h1></div><div className="environment"><span className="status-dot"/>{catalog.model_backend==='sagemaker'?'Inferencia AWS SageMaker':'Inferencia local · PyTorch'}<small>{catalog.event_transport==='rabbitmq'?'Eventos RabbitMQ':'Eventos locales'}</small></div></div>
 {page==='coach'?<CoachPanel/>:page==='table'?<main className="workspace"><aside className="setup"><div className="panel-head"><span className="step-number">01</span><h2>Prepara la situación</h2></div><label>Situación<select aria-label="Situación" value={scenario} onChange={e=>{setScenario(e.target.value);setShowCards(true);}}>{catalog.scenarios.map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label><div className="setup-facts"><div><span>Modalidad</span><b>Cash · 6-max</b></div><div><span>Stack inicial</span><b>100 BB</b></div><div><span>Ciegas</span><b>0,5 / 1 BB</b></div></div><div className="hand-selection"><div className="label-line"><span>Tus cartas</span><button className="text-button" onClick={()=>setShowCards(!showCards)}>{showCards?'Ocultar mazo':'Cambiar cartas'}</button></div><div className="hero-cards">{[0,1].map(i=><Card key={i} code={cards[i]} onClick={()=>{if(cards[i])pick(cards[i]);setShowCards(true);}}/>)}</div><small>Selecciona dos cartas del mazo.</small></div>{showCards&&<div className="deck" aria-label="Selector de cartas">{ranks.map(rank=><div className="deck-row" key={rank}>{Object.keys(suits).map(suit=><Card small key={rank+suit} code={rank+suit} selected={cards.includes(rank+suit)} onClick={()=>pick(rank+suit)}/>)}</div>)}</div>}<div className="scope-note"><b>Un alcance claro</b><p>Aperturas por posición y defensa de BB frente a BTN. Sin flop, turn ni river.</p></div></aside>
 <section className="table-section" aria-label="Mesa Six Max"><div className="table-title"><span>NL HOLD’EM</span><span>100 BB · SIN ANTES</span></div><div className="poker-table"><div className="felt"><span className="table-watermark">PREFLOP<br/><b>SIX MAX</b></span><div className="pot"><span>BOTE</span><b>{pot.toLocaleString('es-CL')} <small>BB</small></b></div><div className="table-message">{result?'Análisis completado':ready?'Tu turno':`Actúa ${actions[step]?.position}`}</div></div>{positions.map((pos,i)=>{const hero=pos===node.hero;const played=visibleActions.find(a=>a.position===pos);const folded=played?.action==='fold';const current=!ready&&actions[step]?.position===pos;const blind=pos==='SB'?.5:pos==='BB'?1:0;const contribution=played?.action==='raise'?played.raise_to_bb:blind;return <div className={`seat seat-${i} ${hero?'hero':''} ${folded?'folded':''} ${current?'current':''}`} key={pos}><div className="seat-top"><b>{pos}</b>{hero?<span className="hero-label">TÚ</span>:pos==='BTN'?<span className="dealer">D</span>:null}</div><div className="seat-cards"><Card small code={hero?cards[0]:null}/><Card small code={hero?cards[1]:null}/></div><span className="stack">{(100-contribution).toLocaleString('es-CL')} <small>BB</small></span><span className="seat-action">{played?played.action==='fold'?'Fold':`Sube a ${played.raise_to_bb}`:hero?'Héroe':contribution?`Ciega ${contribution}`:'En espera'}</span></div>})}</div><div className="action-strip"><div><span className="eyebrow">SECUENCIA PREVIA</span><div className="action-timeline">{actions.length?actions.map((a,i)=><button key={a.position} className={i<step?'done':i===step?'next':''} onClick={()=>{setStep(i+1);setResult(null);}} disabled={i>step||!!result} aria-label={`Registrar ${a.position} ${a.action}`}><b>{a.position}</b><span>{a.action==='fold'?'Fold':`Raise ${a.raise_to_bb}`}</span></button>):<p>UTG es el primero en actuar.</p>}</div></div>{!ready?<button className="secondary" onClick={()=>setStep(actions.length)}>Completar secuencia</button>:<span className="turn-indicator">Es tu turno · {node.hero}</span>}</div><div className="table-bottom"><p>Las cartas de tus rivales permanecen ocultas.</p><button className="quiet" onClick={reset}>Reiniciar situación</button></div></section>
 <aside className="analysis-panel"><div className="panel-head"><span className="step-number">02</span><h2>Analiza tu decisión</h2></div>{error&&<p role="alert" className="error">{error}</p>}{!result?<div className="analysis-empty"><span className="empty-symbol">♠</span><h3>Todo empieza con<br/>una buena pregunta.</h3><p>Elige tus cartas y completa las acciones hasta tu turno.</p><div className="check-line"><span>{cards.length===2?'✓':'○'}</span> Dos cartas seleccionadas</div><div className="check-line"><span>{ready?'✓':'○'}</span> Secuencia completada</div><button className="primary" onClick={analyze} disabled={busy||cards.length!==2||!ready}>{busy?'Consultando el modelo…':'Analizar mi mano'}</button></div>:<div className="result" aria-live="polite"><p className="eyebrow">RECOMENDACIÓN DEL MODELO</p><h3 className={`decision ${result.action}`}>{words[result.action]}</h3>{result.raise_to_bb&&<p className="raise-amount">a {result.raise_to_bb} BB</p>}<p className="hand-summary">{result.state.hand} <span>desde</span> {result.state.hero}</p><div className={`reference ${result.matches_reference?'match':'mismatch'}`}><span>{result.matches_reference?'✓ Coincide con la referencia':'Difiere de la referencia'}</span><b>{words[result.reference_action]}</b></div><div className="scores"><span>Puntuaciones del clasificador</span>{Object.entries(result.scores).map(([action,score])=><div key={action}><label>{words[action]}</label><div className="score-track"><i style={{width:`${score*100}%`}}/></div><b>{(score*100).toFixed(1)}%</b></div>)}<small>Estas puntuaciones no son probabilidades de ganar.</small></div><div className="explanation"><h4>Cómo leer el resultado</h4><p>La IA aproxima una política de entrenamiento para <b>{result.state.hand}</b> en <b>{result.state.hero}</b>.</p><p className="range-rule">Referencia: {result.explanation.reference_rule}</p></div><button className="secondary full" onClick={comparisons} disabled={busy}>Comparar otras posiciones</button>{compare&&<div className="comparisons">{compare.comparisons.map(c=><div key={c.scenario}><span>{c.label}</span><b>{words[c.action]}</b></div>)}</div>}<div className="model-meta"><span>Inferencia <b>{result.inference_ms.toFixed(1)} ms</b></span><span>Versión <code>{result.model_version}</code></span><span>ID <code>{result.id.slice(0,8)}</code></span></div><button className="primary" onClick={()=>{reset();}}>Estudiar otra mano</button></div>}<div className="mini-stats"><span>Análisis en tu historial</span><b>{dashboard?.total||0}</b><button className="text-button" onClick={()=>{setPage('history');refresh();}}>Ver historial</button></div></aside></main>:<main className="history-page"><div className="stat-grid"><div><span>Análisis realizados</span><b>{dashboard?.total||0}</b></div><div><span>Coincidencias con referencia</span><b>{dashboard?.total?Math.round(dashboard.matches_reference/dashboard.total*100):0}%</b></div><div><span>Eventos procesados</span><b>{dashboard?.processed_events||0}</b></div><div><span>Transporte de eventos</span><b className="small-value">{dashboard?.event_transport==='rabbitmq'?'RabbitMQ':'Local'}</b></div></div><section className="history-section"><div className="history-heading"><div><p className="eyebrow">ÚLTIMOS 20 ANÁLISIS</p><h2>Cada decisión deja una pista.</h2></div><button className="secondary" onClick={refresh}>Actualizar</button></div>{dashboard?.recent.length?<div className="history-table"><table><thead><tr><th>Mano</th><th>Situación</th><th>Modelo</th><th>Referencia</th><th>Inferencia</th><th>Fecha</th></tr></thead><tbody>{dashboard.recent.map(r=><tr key={r.id}><td><b>{r.state.hand}</b></td><td>{catalog.scenarios.find(s=>s.id===r.scenario)?.label}</td><td><span className={`action-tag ${r.action}`}>{words[r.action]}</span></td><td>{words[r.reference_action]}</td><td>{r.inference_ms.toFixed(1)} ms</td><td>{new Date(r.created_at).toLocaleString('es-CL')}</td></tr>)}</tbody></table></div>:<div className="no-history"><p>Tu historial empieza con la primera mano.</p><button className="primary" onClick={()=>setPage('table')}>Ir a la mesa</button></div>}</section></main>}
 </>}
 <footer><span>Preflop Six Max · Arquitectura de Sistemas IA</span><span>Política didáctica propia · No GTO · Solo preflop</span><a href="/docs" target="_blank" rel="noreferrer">Documentación API</a></footer></div>;
}
createRoot(document.getElementById('root')).render(<App/>);
