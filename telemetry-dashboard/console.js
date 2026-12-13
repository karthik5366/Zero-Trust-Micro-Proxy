'use strict';
(() => {
  const {esc, human, short, tone, decision, normalizeRule} = Zeta;
  const $ = id => document.getElementById(id);
  const paths = {
    grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    box:'M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10 M8 4l9 5',
    policy:'M4 4h6m4 0h6M4 12h11m4 0h1M4 20h2m4 0h10 M10 2h4v4h-4zM15 10h4v4h-4zM6 18h4v4H6z',
    list:'M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5',
    key:'M14 14a6 6 0 1 0-4-4l-8 8v4h5v-3h3v-2zM16 7h1',
    lab:'M9 3h6 M10 3v6L4 19a1.5 1.5 0 0 0 1.4 2.2h13.2A1.5 1.5 0 0 0 20 19L14 9V3 M8 14h8',
    moon:'M21 13A9 9 0 1 1 11 3a7.5 7.5 0 0 0 10 10z',
    sun:'M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
    lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
    unlock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0M12 14v3',
    refresh:'M20 10a8.5 8.5 0 0 0-15-4L3 9m0-6v6h6M4 14a8.5 8.5 0 0 0 15 4l2-3m0 6v-6h-6',
    shield:'M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8.5 11.5l2.5 2.5 5-5',
    compass:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M16 8l-2.5 5.5L8 16l2.5-5.5z',
    arrow:'M4 12h16m-6-6 6 6-6 6',
    pulse:'M2 12h5l4-9 4 18 3-9h4',
    chain:'M9 14a5 5 0 0 0 7 0l4-4a5 5 0 1 0-7-7l-2 2M15 10a5 5 0 0 0-7 0l-4 4a5 5 0 1 0 7 7l2-2',
    ban:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M5 5l14 14',
    edit:'M4 16 17 3l4 4-13 13-5 1z M14 6l4 4',
    copy:'M8 8h13v13H8zM16 5V3H3v13h2',
    verify:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M7 12l3.5 3.5L17 9',
    pause:'M8 6v12m8-12v12',
    play:'M7 4v16l12-8z',
    search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
    plus:'M4 12h16M12 4v16',
    close:'M6 6l12 12M18 6 6 18',
    clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
    server:'M3 3h18v7H3zM3 14h18v7H3zM6 6.5h1M6 17.5h1',
    stream:'M4 12a8 8 0 0 1 16 0M8 12a4 4 0 0 1 8 0M12 12v9M9 21h6',
    route:'M5 6a2 2 0 1 1 0 .1M7 6h9a3 3 0 0 1 0 6H8a3 3 0 0 0 0 6h13m-3-3 3 3-3 3'
  };
  const icon = name => '<svg viewBox="0 0 24 24" class="icon" aria-hidden="true"><path d="'+paths[name]+'"/></svg>';
  document.querySelectorAll('[data-icon]').forEach(el => { el.outerHTML = icon(el.dataset.icon); });
  const fmt = n => n == null ? '—' : n.toLocaleString('en-US');
  const latency = us => us == null ? '—' : us < 1000 ? fmt(us)+' µs' : (us/1000).toFixed(2)+' ms';
  const date = s => s && !isNaN(Date.parse(s)) ? new Date(s).toLocaleString() : '—';
  const clock = new Intl.DateTimeFormat('en-GB', {hour:'2-digit', minute:'2-digit', second:'2-digit'});
  const time = s => s && !isNaN(Date.parse(s)) ? clock.format(new Date(s)) : '—';
  const elapsed = s => s<60 ? s+'s' : s<3600 ? Math.floor(s/60)+'m' : Math.floor(s/3600)+'h '+Math.floor(s%3600/60)+'m';
  const tag = (label,color='') => '<span class="tag '+color+'"><b class="dot"></b>'+esc(label)+'</span>';
  const empty = label => '<div class="empty">'+icon('list')+esc(label)+'</div>';
  const notice = (label,color='bad') => '<div class="notice '+color+'">'+esc(label)+'</div>';
  const summary = (obj, cls='') => '<dl class="'+cls+'">'+Object.entries(obj).map(([k,v]) =>
    '<dt>'+esc(k)+'</dt><dd>'+esc(v ?? '—')+'</dd>').join('')+'</dl>';
  const table = (columns, rows) => '<table><thead><tr>'+columns.map(c=>'<th scope="col">'+esc(c)+'</th>').join('')+
    '</tr></thead><tbody>'+rows.join('')+'</tbody></table>';
  const params = new URLSearchParams(location.search);
  const pages = {overview:'Gateway overview', workloads:'Workloads', policies:'Policies & discovery', audit:'Audit log', certificates:'Certificates'};
  let page, status, history=[], frozen=null, streamed=false, registry=null, ca=null, caError='', authToken='', authEpoch=0;
  let statusError='', historyError='', pending=false, toastTimer, renderTimer, caPort=Zeta.caAddress(location.port,params.get('caPort'));
  let registryError='', lastSync=0, lastHistory=0;
  const modal = $('modal');
  $('labLink').hidden = params.get('lab') !== '1';
  $('endpoint').textContent = location.host;
  function applyTheme(theme) {
    const dark = theme==='dark';
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    $('theme').innerHTML = icon(dark?'sun':'moon');
    $('theme').title = 'Switch to '+(dark?'light':'dark')+' theme';
    $('theme').setAttribute('aria-label',$('theme').title);
  }
  let initialTheme;
  try { initialTheme = localStorage.getItem('zs-theme'); } catch {}
  applyTheme(initialTheme || (matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'));
  $('theme').onclick = () => {
    const next = document.documentElement.dataset.theme==='dark'?'light':'dark';
    applyTheme(next);
    try { localStorage.setItem('zs-theme',next); } catch {}
  };
  function toast(msg,error=false) {
    clearTimeout(toastTimer);
    $('toast').textContent = msg;
    $('toast').className = error?'bad':'';
    $('toast').hidden = false;
    toastTimer=setTimeout(()=>{ $('toast').hidden=true; },5000);
  }
  function alerts() {
    const warnings = [];
    if (statusError) warnings.push(notice(statusError+(status?' Showing the last successful snapshot.':' Retrying automatically.')));
    if (historyError) warnings.push(notice(historyError,'warn'));
    if (status?.mode==='learning') warnings.push(notice('Learning is active. Unmatched requests may reach backends. Return to Enforce after observing traffic.','warn'));
    const m=status?.metrics;
    if (status?.ledger?.intact===false) warnings.push(notice(status.ledger.error_msg || 'Audit verification failed. Inspect the ledger before relying on this log.'));
    if (m?.write_errors || m?.dropped) warnings.push(notice('Incomplete audit history. '+fmt(m.write_errors)+' write errors and '+fmt(m.dropped)+' dropped events since startup.'));
    $('alerts').innerHTML = warnings.join('');
    const state = statusError ? ['Offline','bad'] : !status ? ['Connecting',''] : streamed ? ['Live','good'] : ['Polling','warn'];
    $('health').innerHTML = '<b class="dot"></b>'+state[0];
    $('health').className='tag '+state[1];
  }
  function renderStatus() {
    alerts();
    if (!status) return;
    $('version').textContent='v'+status.version;
    $('uptime').textContent='Up '+elapsed(status.uptime_sec);
    $('updated').textContent='Last sync '+clock.format(lastSync);
    for (const mode of ['learning','enforce']) {
      $(mode).setAttribute('aria-pressed', status.mode===mode);
      $(mode).disabled = Boolean(statusError || pending || mode === status.mode);
    }
    const count=status.discovered_rules?.length || 0;
    $('discoveredCount').textContent=fmt(count);
    $('discoveredCount').hidden=!count;
    if (page==='overview') renderSystem();
    if (page==='audit') renderLedger();
    if (page==='policies') renderPolicy();
    if (page==='certificates') renderCA();
    renderTraffic();
  }
  function renderStats() {
    const m=status.metrics, s=Zeta.summary(m,history);
    const ratio = n => s.total ? (100*n/s.total).toFixed(1)+'% of traffic' : 'No traffic yet';
    const tiles=[
      ['Traffic events',fmt(s.total),'Since gateway start','pulse',''],
      ['Allowed',fmt(m.allow),ratio(m.allow),'verify','good'],
      ['Blocked',fmt(s.blocked),fmt(m.deny)+' policy · '+fmt(m.tls_reject)+' TLS · '+fmt(m.rate_limited)+' rate','ban','bad'],
      ['Median latency',latency(s.median),s.sampled ? 'Latest '+s.sampled+' HTTP calls' : 'Awaiting HTTP traffic','clock','info']
    ];
    $('stats').innerHTML=tiles.map(([key,value,note,symbol,color])=>'<div class="stat"><span class="stat-label">'+key+
      '</span><span class="badge '+color+'">'+icon(symbol)+'</span><strong>'+esc(value)+'</strong><small>'+esc(note)+'</small></div>').join('');
    $('stats').title='Traffic excludes control events. Other outcomes include '+fmt(m.shadow_deny)+' learning passes and '+fmt(m.error)+' errors. Latency is sampled from recent HTTP events.';
  }
  function renderSystem() {
    const ledger=status.ledger;
    const lines = [
      ['stream','Event stream',streamed ? tag('Connected','good') : tag('Reconnecting','warn')],
      ['chain','Audit chain',ledger.intact ? tag(fmt(ledger.verified_records)+' checked','good') : tag('Check failed','bad')],
      ['key','Micro-CA',caError ? tag('Unavailable','warn') : ca ? tag('Online','good') : tag('Checking')],
      ['policy','Access rules','<strong>'+fmt(status.rules?.length || 0)+' active</strong>'],
      ['ban','Revocations',status.revoked_identities?.length ? tag(fmt(status.revoked_identities.length)+' active','bad') : '<strong>None</strong>']
    ];
    $('system').innerHTML=lines.map(([key,label,value])=>'<div class="system-line"><div class="row">'+icon(key)+label+'</div>'+value+'</div>').join('');
  }
  function renderMap(ids,routes) {
    const origin = ids.slice(0,6), targets=routes.slice(0,6);
    const max = Math.max(1, origin.length, targets.length);
    const recent=history.find(Zeta.isRequest);
    const height=matchMedia('(max-width:520px)').matches?36:40;
    const step=height+7, viewHeight=max*step-7;
    function wire(row,i,rows,source) {
      const y=50+(i-(rows.length-1)/2)*100*step/viewHeight;
      const color=tone(row.last);
      const hot=row.last && row.last.index===recent?.index && Date.now()-Date.parse(row.last.timestamp)<4500;
      const d=source ? 'M0 '+y+' C23 '+y+' 24 50 50 50' : 'M50 50 C76 50 77 '+y+' 100 '+y;
      return '<path class="'+color+(hot?' hot':'')+'" d="'+d+'"/>';
    }
    function node(row,source) {
      const name=source?row.label:row.path;
      const detail=source?row.id:row.target;
      const hint=detail+' · '+(row.last? decision(row.last.decision)+' at '+time(row.last.timestamp):'No recent HTTP event');
      const key=source?'data-identity="'+esc(row.id)+'"':'data-route="'+esc(row.path)+'"';
      return '<button class="node'+(row.revoked?' revoked':'')+'" '+key+' title="'+esc(hint)+'">'+icon(source?'box':'server')+
        '<span>'+esc(name)+'</span>'+(row.revoked?icon('ban'):'<b class="dot '+tone(row.last)+'"></b>')+'</button>';
    }
    const markup='<div class="network"><svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none" class="wires">'+
      origin.map((r,i)=>wire(r,i,origin,true)).join('')+targets.map((r,i)=>wire(r,i,targets,false)).join('')+
      '</svg><div class="nodes" aria-label="Identities">'+(origin.map(r=>node(r,true)).join('')||'<small>No identities yet</small>')+
      '</div><div class="hub"><img src="shield.svg" width="32" height="35" alt=""><strong>Gateway</strong><small>'+esc(human(status.mode))+
      '</small></div><div class="nodes" aria-label="Route prefixes">'+targets.map(r=>node(r,false)).join('')+'</div></div>';
    replaceIfChanged('map',markup);
    $('lastCall').textContent = ids.length+' identities · '+routes.length+' routes'+(Math.max(ids.length,routes.length)>6?' · up to 6 shown':'');
  }
  function replaceIfChanged(id,html) {
    const target=$(id);
    if (target.previousHTML===html) return;
    const focus=target.contains(document.activeElement)?[...target.querySelectorAll('button')].indexOf(document.activeElement):-1;
    target.innerHTML=html;
    target.previousHTML=html;
    if (focus>=0) target.querySelectorAll('button')[focus]?.focus({preventScroll:true});
  }
  function renderLedger() {
    const l=status.ledger,m=status.metrics;
    $('ledger').innerHTML=summary({
      'Verification':l.intact?'Passed':'Failed','Checked through':fmt(l.verified_records)+' records',
      'Last verification':date(l.last_verified_at),'Written records':fmt(l.written_records),
      'Queue depth':fmt(m.queue_depth),'Dropped events':fmt(m.dropped),'Write errors':fmt(m.write_errors),
      'Latest hash':l.latest_hash,'Learning passes':fmt(m.shadow_deny),'Gateway errors':fmt(m.error)
    },'facts');
  }
  function renderWorkloads(ids,routes) {
    const rows=ids.map(item=>{
      const state=item.fixed?tag('Policy block','bad'):item.revoked?tag('Revoked','bad'):item.rules?tag('Rules present','info'):tag('No grant');
      return '<tr><td><strong>'+esc(item.label)+'</strong><small>'+esc(item.id)+'</small></td><td>'+state+'</td><td>'+fmt(item.rules)+
        '</td><td>'+(item.last?tag(decision(item.last.decision),tone(item.last)):'—')+'</td><td>'+
        '<button class="mini" data-identity="'+esc(item.id)+'">Manage</button></td></tr>';
    });
    replaceIfChanged('identities',rows.length?table(['Identity','State','Rules','Latest decision','Access'],rows):empty('No workload identities available yet.'));
    replaceIfChanged('routes',table(['Path prefix','Backend','Last observed call'],routes.map(r=>'<tr><td class="mono">'+esc(r.path)+'</td><td class="mono">'+esc(r.target)+'</td><td>'+date(r.last?.timestamp)+'</td></tr>')));
  }
  function renderPolicy() {
    const rules=(status.rules || []).map(normalizeRule);
    const discovered=(status.discovered_rules || []).map(normalizeRule);
    $('policyHint').textContent='Revision '+(status.policy_revision || 'unavailable')+' · Access requires a matching identity, method and path prefix in Enforce mode.';
    const cells=r=>'<td class="wrap-text" title="'+esc(r.identity)+'">'+esc(short(r.identity))+'</td><td class="mono">'+esc(r.methods.join(', '))+'</td><td class="mono">'+esc(r.path_prefix)+'</td>';
    replaceIfChanged('permissions',rules.length ? table(['Identity','Methods','Path prefix','Rate limit'],rules.map(r=>
      '<tr>'+cells(r)+'<td>'+(r.rate?esc(r.rate)+' /s':'Default')+'</td></tr>')):empty('No active access rules.'));
    const suggestions=discovered.map((r,i)=>'<tr>'+cells(r)+'<td><button class="mini" data-grant="'+i+'">Review grant</button></td></tr>');
    replaceIfChanged('discovery',discovered.length?table(['Identity','Methods','Path prefix','Action'],suggestions):empty('No unapproved discoveries in this session.'));
    $('copyDiscovery').disabled = !discovered.length;
  }
  function renderCA() {
    $('caStatus').innerHTML = caError ? notice(caError,'warn') : ca ? summary({
      'Root authority':ca.ca_subject, 'Root expires':date(ca.ca_expires_at),
      'Pending tokens':fmt(ca.active_tokens),'Issued records':fmt(ca.issued_count)
    },'facts') : empty('Waiting for Micro-CA…');
    if (registryError) return replaceIfChanged('certs',empty(registryError));
    if (!registry) return replaceIfChanged('certs',empty('Use admin access to load the CA registry.'));
    const rows=registry.map(r=>'<tr><td><strong>'+esc(r.service)+'</strong><small>'+esc(r.spiffe_id)+'</small></td><td class="mono">'+esc(r.serial)+'</td><td>'+
      esc(human(r.type))+'</td><td>'+date(r.issued_at)+'</td><td>'+(Date.parse(r.expires_at)<Date.now()?tag('Expired','bad')+' ':'')+date(r.expires_at)+'</td></tr>');
    replaceIfChanged('certs',rows.length?table(['Identity','Serial','Issue type','Issued','Expires'],rows):empty('This CA has no issued records to show.'));
  }
  function renderTraffic() {
    if (status && (page==='overview' || page==='workloads')) {
      const ids=Zeta.identities(status,history,registry);
      const routes=Zeta.routes(status,history);
      if (page==='overview') {
        renderStats();
        renderMap(ids,routes);
      } else renderWorkloads(ids,routes);
    }
    if (page==='overview'||page==='audit') renderEvents();
  }
  function renderEvents() {
    const events = frozen || history;
    const filtered=Zeta.select(events,$('filter').value,$('search').value);
    const rows = page==='overview' ? filtered.slice(0,8) : filtered;
    $('clear').hidden=!$('filter').value && !$('search').value;
    $('resultCount').textContent=(frozen?'Paused · ':'')+fmt(rows.length)+' of '+fmt(filtered.length)+' matches';
    if (!rows.length) {
      return replaceIfChanged('events',empty(events.length?'No events match these filters.':historyError||'No events yet. Traffic through the gateway will appear here.'));
    }
    const body=rows.map(e=>'<tr class="event" data-event="'+e.index+'"><td><button class="link" aria-label="Inspect record '+e.index+'">#'+e.index+
      '</button></td><td title="'+esc(date(e.timestamp))+'">'+time(e.timestamp)+'</td><td>'+tag(decision(e.decision),tone(e))+
      '</td><td class="clip" title="'+esc(e.identity)+'">'+esc(short(e.identity))+'</td><td class="mono clip" title="'+esc(e.path)+'"><span class="method">'+
      esc(e.method)+'</span>'+esc(e.path)+'</td><td>'+ (e.method==='TLS_HANDSHAKE'?'TLS':esc(e.status_code)) +'</td><td>'+
      (Zeta.isRequest(e)?latency(e.duration_us):'—')+'</td></tr>');
    replaceIfChanged('events',table(['Record','Local time','Decision','Identity','Request','Status','Latency'],body));
  }

  // Mutating requests always use a short-lived, in-memory admin session.
  async function request(path, {body, admin=false, timeout=7000}={}) {
    const headers={Accept:'application/json'};
    if (admin) {
      if (!authToken) throw Error('Enter the admin token, then repeat this action.');
      headers['X-ZetaShield-Admin-Token']=authToken;
    }
    if (body!==undefined) headers['Content-Type']='application/json';
    const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),timeout);
    try {
      const res=await fetch('/api/v1/'+path, {
        cache:'no-store', redirect:'error', mode:'same-origin', credentials:'omit',
        method:body===undefined?'GET':'POST', headers, signal:controller.signal,
        body:body===undefined ? undefined : JSON.stringify(body)
      });
      const payload=await res.json().catch(()=>null);
      if (res.status===401 && admin && headers['X-ZetaShield-Admin-Token']===authToken) {
        setAdmin('');
        throw Error('Admin authorization was rejected. Close this dialog and enter a valid token.');
      }
      if (!res.ok) throw Error(payload?.error || 'Request failed (HTTP '+res.status+').');
      if (payload===null && path!=='audit') throw Error('Expected a JSON response from the gateway.');
      return payload;
    } catch (err) {
      if (err.name==='AbortError') throw Error('Request timed out. Refresh to check the current state before retrying.');
      if (err instanceof TypeError) throw Error('Could not reach the control API. Check the gateway or SSH tunnel.');
      throw err;
    } finally { clearTimeout(timer); }
  }
  let currentDialog=0;
  function close() {
    currentDialog++;
    modal.close();
    $('body').replaceChildren();
    $('dialogActions').replaceChildren();
  }
  $('close').onclick=close;
  modal.oncancel=e=>{e.preventDefault();close();};
  function dialog(title,html,actions=[],large=false) {
    const seq=++currentDialog;
    $('modalTitle').textContent=title;
    $('body').innerHTML=html;
    $('dialogError').hidden=true;
    $('dialogActions').replaceChildren();
    modal.className=large?'large':'';
    for (const [label,run,cls=''] of actions) {
      const button=document.createElement('button');
      button.textContent=label;
      button.className=cls;
      button.onclick=async()=>{
        if(seq!==currentDialog)return;
        $('dialogError').hidden=true;
        button.disabled=true;
        button.textContent='Working…';
        try { await run(); }
        catch(error) {
          if(seq===currentDialog){
            $('dialogError').hidden=false;
            $('dialogError').textContent=error.message;
          } else toast(error.message,true);
        } finally {button.disabled=false;button.textContent=label;}
      };
      $('dialogActions').append(button);
    }
    $('dialogActions').hidden=!actions.length;
    if(!modal.open)modal.showModal();
    $('body').scrollTop=0;
    $('body').querySelector('input:not([readonly]), textarea')?.focus();
  }
  async function copy(value) {
    if (!navigator.clipboard) throw Error('Clipboard access requires a secure origin. Select and copy the text manually.');
    await navigator.clipboard.writeText(value);
  }
  let lockTimer;
  function setAdmin(token) {
    clearTimeout(lockTimer);
    authEpoch++;
    authToken=token;
    registry=null;
    registryError='';
    $('auth').innerHTML=icon(token?'unlock':'lock')+'<span id="authLabel">'+(token?'Lock':'Admin')+'</span>';
    $('auth').title=token?'Lock console and forget admin token':'Enter admin token';
    $('auth').setAttribute('aria-label',$('auth').title);
    if (token) lockTimer=setTimeout(()=>{
      setAdmin('');
      if (modal.open) close();
      toast('Admin session ended after 15 minutes.');
    },15*60*1000);
    renderCA();
    renderTraffic();
  }
  function withAdmin(action) {
    if (authToken) return action();
    dialog('Admin access',
      '<p>Enter the gateway admin token to continue. It stays in this page’s memory for up to 15 minutes. Lock the console to clear it sooner.</p>'+
      '<label>Admin token<input id="token" type="password" autocomplete="off" spellcheck="false" placeholder="ZS_ADMIN_TOKEN"></label>'+
      '<small>Use the local gateway or a trusted SSH tunnel. The server checks the token when you make a protected request.</small>',
      [['Cancel',close],['Continue',async()=>{
        const token=$('token').value.trim();
        if (!token || /[\r\n]/.test(token)) throw Error('Enter a valid token.');
        setAdmin(token);
        close();
        await action();
      },'primary']]);
    $('token').onkeydown=e=>{if(e.key==='Enter') $('dialogActions').lastElementChild.click();};
  }
  let registryLoading=false;
  async function loadRegistry() {
    if (!authToken || registryLoading) return;
    const epoch = authEpoch;
    registryLoading=true;
    $('registry').disabled=true;
    try {
      const {issued}=await request('ca/issued',{admin:true});
      if (epoch===authEpoch) {
        registry=issued || [];
        registryError='';
      }
    } catch(e) {
      if (epoch===authEpoch || !authToken) {
        registryError=e.message;
        registry=null;
        toast(e.message,true);
      }
    } finally {
      registryLoading=false;
      $('registry').disabled=false;
      renderCA();
      renderTraffic();
    }
  }
  $('auth').onclick=()=>{
    if (authToken) {
      setAdmin('');
      toast('Admin token cleared.');
    } else withAdmin(loadRegistry);
  };
  $('registry').onclick=()=>withAdmin(loadRegistry);
  async function mutate(path,body,message) {
    if (pending) throw Error('Another change is in progress.');
    pending=true;
    const seq=currentDialog;
    try {
      const result=await request(path,{body,admin:true,timeout:30000});
      if (seq===currentDialog) close();
      toast(typeof message==='function'?message(result):message, result?.intact===false);
      return result;
    } finally {
      pending=false;
      refresh(true);
    }
  }
  function switchMode(mode) {
    const warning=mode==='learning';
    withAdmin(()=>dialog(warning?'Enable Learning mode?':'Return to Enforce mode?',
      warning ? notice('Unmatched requests may be forwarded to real services. Use only in an isolated environment.','warn')+
        '<p>Review the resulting suggestions under Policies. Switch back to Enforce when finished.</p>' :
        '<p>Unmatched requests will be denied. Approved rules and emergency revocations still apply.</p>',
      [['Cancel',close],[warning?'Enable Learning':'Enforce now',()=>mutate('mode',{mode},'Gateway mode changed to '+human(mode)+'.'),warning?'danger':'primary']]));
  }
  $('learning').onclick=()=>switchMode('learning');
  $('enforce').onclick=()=>switchMode('enforce');
  $('verify').onclick=()=>withAdmin(()=>dialog('Verify the audit file',
    '<p>The gateway will recompute the SHA-256 chain on disk. Large files can take time to read.</p>',
    [['Cancel',close],['Verify file',()=>mutate('audit/verify',{},r=>r.intact?fmt(r.verified_records)+' audit records verified.':r.error_msg||'Audit check failed.'),'primary']]));
  $('openLedger').onclick=()=>{ location.hash='audit'; };
  function inspect(index) {
    const e=(frozen||history).find(row=>row.index===index);
    if (!e) return toast('Record left the recent event window. Inspect the full file on the gateway.',true);
    const raw=JSON.stringify(e,null,2);
    dialog('Audit record #'+e.index,
      '<div>'+tag(decision(e.decision),tone(e))+'</div><p>'+esc(e.reason || 'No reason recorded.')+'</p>'+
      summary({'Local time':date(e.timestamp),'Identity':e.identity,'Client':e.client_ip,'Request':e.method+' '+e.path,
        'Backend':e.target_backend,'Status':e.method==='TLS_HANDSHAKE'?'TLS rejected · 495 is an internal label':e.status_code,
        'HTTP duration':Zeta.isRequest(e)?latency(e.duration_us):'—','Policy revision':e.policy_revision||'—',
        'Previous hash':e.prev_hash,'Record hash':e.entry_hash})+
      '<details><summary>Raw JSON</summary><pre>'+esc(raw)+'</pre></details>',
      [['Copy JSON',async()=>{await copy(raw);close();toast('Record copied.');}],['Done',close,'primary']],true);
  }
  $('events').onclick=e=>{
    const el=e.target.closest('[data-event]');
    if(el)inspect(+el.dataset.event);
  };
  function filterLog(text) {
    $('search').value=text;
    $('filter').value='';
    location.hash='audit';
    renderEvents();
  }
  function explainIdentity(id) {
    const item=Zeta.identities(status,history,registry).find(row=>row.id===id);
    if (!item) return toast('Identity has left the recent event window.',true);
    const action=item.emergency?'unrevoke':'revoke';
    const buttons=[['View events',()=>{close();filterLog(short(id));}]];
    if (!item.fixed || item.emergency) {
      buttons.push([item.emergency?'Remove revocation':'Revoke access',()=>withAdmin(()=>confirmRevoke(id,action)),item.emergency?'primary':'danger']);
    }
    const rules=(status.rules||[]).map(normalizeRule).filter(r=>Zeta.full(r.identity)===id);
    dialog(item.label,
      summary({'Identity':id,'Latest request':item.last?item.last.method+' '+item.last.path:'—',
        'Last decision':item.last?decision(item.last.decision):'—','Rules':fmt(item.rules)})+
      (item.fixed?notice('The active policy blocks this identity. Edit the YAML to change the policy block.','warn'):'')+
      (item.emergency?notice('An emergency revocation is active.'):'')+
      (rules.length?'<h3>Policy permissions</h3><pre>'+esc(rules.map(r=>r.methods.join(', ')+'   '+r.path_prefix).join('\n'))+'</pre>':'<p>No matching policy permissions.</p>'),
      buttons);
  }
  function confirmRevoke(id,action) {
    const remove=action==='unrevoke';
    dialog(remove?'Remove emergency revocation?':'Revoke access?',
      '<pre>'+esc(id)+'</pre><p>'+(remove?'Existing rules and any policy blocks continue to apply.':'The gateway will deny future requests from this identity. This does not cancel an in-flight request or invalidate a certificate at another server.')+'</p>',
      [['Cancel',close],[remove?'Remove revocation':'Revoke',()=>mutate('revoke',{identity:id,action},remove?'Emergency revocation removed.':'Identity revoked.'),remove?'primary':'danger']]);
  }
  $('manualRevoke').onclick=()=>withAdmin(()=>dialog('Revoke an identity',
    '<label>Workload name or SPIFFE URI<input id="manualId" autocomplete="off"></label>',
    [['Cancel',close],['Review',()=>{
      const name=$('manualId').value.trim();
      if (!name||/\s/.test(name)) throw Error('Enter an identity without spaces.');
      confirmRevoke(Zeta.full(name),'revoke');
    },'primary']]));
  $('identities').onclick=$('map').onclick=e=>{
    const node=e.target.closest('button');
    if (node?.dataset.identity) explainIdentity(node.dataset.identity);
    if (node?.dataset.route) filterLog(node.dataset.route);
  };
  $('discovery').onclick=e=>{
    const el=e.target.closest('[data-grant]');
    if (!el) return;
    const r=normalizeRule(status.discovered_rules[+el.dataset.grant]);
    withAdmin(()=>dialog('Approve this permission?',
      summary({'Identity':r.identity,'Methods':r.methods.join(', '),'Path prefix':r.path_prefix})+
      notice('This adds a persistent rule. The prefix may include additional paths. Review the full scope before approving.','warn'),
      [['Cancel',close],['Approve and deploy',()=>mutate('policy/approve',r,'Permission approved.'),'primary']]));
  };
  $('copyDiscovery').onclick=async()=>{
    // JSON is a YAML subset. Serialize strings rather than injecting unquoted paths into YAML.
    const yaml=(status.discovered_rules||[]).map(normalizeRule).map(r=>
      '- identity: '+JSON.stringify(r.identity)+'\n  path_prefix: '+JSON.stringify(r.path_prefix)+'\n  methods: '+JSON.stringify(r.methods)).join('\n');
    try { await copy(yaml);toast('Discovered permissions copied as YAML.'); }
    catch {dialog('Copy discovered rules','<pre>'+esc(yaml)+'</pre>');}
  };
  function editPolicy() {
    dialog('Policy editor','<p>Reading the active policy…</p>',[],true);
    const seq=currentDialog;
    request('policy').then(data=>{
      if (seq!==currentDialog) return;
      const base=data.policy_revision;
      if (!base || !data.yaml) throw Error('A revision-aware gateway is required to edit policy.');
      const showEditor=value=> {
        dialog('Policy editor',
          '<p>Base revision <code>'+esc(base)+'</code>. The server validates changes before deployment. Save a copy of the current policy before editing.</p>'+
          '<textarea id="yaml" aria-label="Policy YAML" spellcheck="false" autocapitalize="off" autocomplete="off"></textarea>',
          [['Copy YAML',async()=>{await copy($('yaml').value);$('dialogError').textContent='Copied to clipboard.';$('dialogError').hidden=false;}],
           ['Cancel',close],['Review changes',()=>{
             const yaml=$('yaml').value;
             if (!yaml.trim() || yaml===data.yaml) throw Error('Edit the policy before reviewing changes.');
             if (status?.policy_revision!==base) throw Error('Policy changed in another session. Copy your draft and reopen the editor.');
             withAdmin(()=>dialog('Deploy policy?',
               notice('This replaces the active policy at revision '+base+'. The new rules affect incoming requests.','warn')+'<pre>'+esc(yaml)+'</pre>',
               [['Back to editor',()=>showEditor(yaml)],['Deploy policy',()=>mutate('policy',{yaml,base_revision:base},
                 r=>'Deployed revision '+r.policy_revision+'.'),'primary']],true));
           },'primary']],true);
        $('yaml').value=value;
      };
      showEditor(data.yaml);
    }).catch(e=>{if(seq===currentDialog)dialog('Policy editor',notice(e.message));});
  }
  $('edit').onclick=editPolicy;
  $('mint').onclick=()=>withAdmin(()=>dialog('Create a single-use join token',
    '<label>Workload name<input id="service" placeholder="summary-reader" autocomplete="off" maxlength="63"></label>'+
    '<label>Certificate lifetime in hours<input type="number" min="1" max="8760" id="lifetime" value="24"></label>'+
    '<label>CA address on the enrollment machine<input type="url" id="address" value="'+esc(caPort)+'" placeholder="http://127.0.0.1:8445"></label>'+
    '<p>Use the actual local or forwarded CA port. Ensure the listener belongs to this CA before entering any token.</p>',
    [['Cancel',close],['Create join token',async()=>{
      const service=$('service').value.trim(),ttl_hours=+$('lifetime').value,address=$('address').value.trim();
      const command=Zeta.enrollCommand(service,address);
      if (!Number.isInteger(ttl_hours)||ttl_hours<1||ttl_hours>8760) throw Error('Choose a whole number of hours from 1 to 8760.');
      const seq=currentDialog;
      const data=await request('ca/tokens',{body:{service,ttl_hours},admin:true});
      if (seq!==currentDialog) return;
      caPort=address;
      dialog('Enroll '+service,
        summary({'Identity':data.spiffe_id,'Token expires':date(data.expires_at),'Lifetime':data.ttl_hours+' hours'})+
        '<p>Run this command from the project root. Enter the single-use token at the hidden prompt.</p><pre>'+esc(command)+'</pre>'+
        '<label>Join token<input type="password" readonly autocomplete="off" id="join"></label>'+
        '<button id="reveal">Reveal token</button><small>Keep this private. Closing this window removes the token from view. Clear the clipboard after use.</small>',
        [['Copy command',async()=>{await copy(command);$('tokenCopy').textContent='Command copied.';}],
         ['Copy token',async()=>{await copy(data.token);$('tokenCopy').textContent='Token copied.';}],['Done',close,'primary']]);
      $('join').value=data.token;
      $('reveal').onclick=()=>{
        $('join').type=$('join').type==='password'?'text':'password';
        $('reveal').textContent=$('join').type==='password'?'Reveal token':'Hide token';
      };
      $('body').insertAdjacentHTML('beforeend','<small id="tokenCopy" role="status"></small>');
      refresh();
    },'primary']]));

  function navigate() {
    const hash=location.hash.slice(1);
    page=Object.hasOwn(pages,hash)?hash:'overview';
    for (const node of document.querySelectorAll('[data-view]')) node.hidden=!node.dataset.view.split(' ').includes(page);
    for(const a of document.querySelectorAll('nav a')) {
      if (a.hash==='#'+page) a.setAttribute('aria-current','page');
      else a.removeAttribute('aria-current');
    }
    $('pageTitle').textContent=pages[page];
    $('feedTitle').textContent=page==='audit'?'Event history':'Recent events';
    $('viewAudit').hidden=page==='audit';
    document.title='ZetaShield · '+pages[page];
    if (page==='certificates' && authToken) loadRegistry();
    renderStatus();
    window.scrollTo(0,0);
  }
  window.onhashchange=navigate;
  window.onresize=()=>{if(page==='overview'&&status)scheduleRender();};
  $('pause').onclick=()=>{
    frozen=frozen?null:history;
    $('pause').innerHTML=frozen?icon('play')+'Resume':icon('pause')+'Pause';
    renderEvents();
  };
  $('filter').onchange=renderEvents;
  $('search').oninput=renderEvents;
  $('clear').onclick=()=>{$('search').value=$('filter').value='';renderEvents();};
  function scheduleRender() {
    if (renderTimer) return;
    renderTimer=setTimeout(()=>{renderTimer=null;renderTraffic();},250);
  }
  let syncRunning=false, queued=false;
  async function refresh(force=false) {
    if (syncRunning) { if(force)queued=true;return; }
    syncRunning=true;
    $('refresh').disabled=true;
    const tasks=[
      request('status').then(data=>{
        if(!data?.metrics || !data.ledger || !data.mode) throw Error('Invalid status data.');
        if(status && (status.uptime_sec>data.uptime_sec || status.ledger.written_records>data.ledger.written_records)) {
          lastHistory=0;
          if(status.ledger.written_records>data.ledger.written_records) history=[];
          registry=null;
        }
        status=data;
        lastSync=Date.now();
        statusError='';
        renderStatus();
      }).catch(e=>{statusError='Status unavailable. '+e.message;alerts();}),
      request('ca/health').then(data=>{
        if(data?.status!=='ok')throw Error('The CA did not report a healthy status.');
        ca=data;caError='';
      }).catch(e=>{caError=e.message;ca=null;})
    ];
    if (force || !streamed || Date.now()-lastHistory>30000) {
      tasks.push(request('audit').then(items=>{
        if (items && !Array.isArray(items)) throw Error('Invalid audit response.');
        history=Zeta.merge(history,items);
        lastHistory=Date.now();
        historyError='';
      }).catch(e=>{historyError='Recent audit events unavailable. '+e.message;}));
    }
    try { await Promise.all(tasks); }
    finally {
      syncRunning=false;
      $('refresh').disabled=false;
      if (force && authToken && page==='certificates')loadRegistry();
      renderStatus();
      if (queued) { queued=false;refresh(true); }
    }
  }
  $('refresh').onclick=()=>refresh(true);
  let source=null, batch=[];
  function connect() {
    if (!window.EventSource || source) return;
    source=new EventSource('/api/v1/events');
    source.onopen=()=>{streamed=true;alerts();refresh(true);};
    source.onmessage=e=>{
      let row;
      try {row=JSON.parse(e.data);} catch {return;}
      if (!row.index) return;
      batch.push(row);
      if (batch.length===1) setTimeout(()=>{
        history=Zeta.merge(history,batch);
        batch=[];
        scheduleRender();
      },120);
    };
    source.onerror=()=>{
      streamed=false;
      alerts();
      if (source?.readyState===EventSource.CLOSED) {
        source=null;
        setTimeout(connect,4000);
      }
    };
  }
  window.addEventListener('pagehide',()=>{
    source?.close();
    source=null;
    if (modal.open) close();
    setAdmin('');
  });
  window.addEventListener('pageshow',e=>{if(e.persisted){connect();refresh(true);}});
  setAdmin('');
  navigate();
  refresh(true);
  connect();
  setInterval(()=>{if(!document.hidden)refresh();},4000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh(true);});
})();
