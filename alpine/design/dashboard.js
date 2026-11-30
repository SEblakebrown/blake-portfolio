const byId = id => document.getElementById(id);
const labels={orders:'Processed orders',successes:'Successful syncs',failures:'Failed attempts',discrepancies:'Discrepancies'};
const groups=[
 ['events','Event and error history',['timestamp','kind','ref','detail']],
 ['queue','Retry and dead-letter queue',['id','sku','status','attempts','error']],
 ['orders','Order history',['platform','external_id','total_cents','status']],
 ['validation','SQL order reconciliation',['external_id','total_cents','line_total']],
 ['inventory','SQL inventory reconciliation',['sku','erp','channel','difference']]
];
function element(tag,text) {const el=document.createElement(tag);el.textContent=text;return el;}
function render(data) {
  byId('metrics').replaceChildren(...Object.entries(labels).map(([key,label])=>{
    const box=element('div',label);box.prepend(element('strong',data.metrics[key]));return box;
  }));
  const pack=data.inventory.find(row=>row.sku==='AC-PACK');
  byId('stock').textContent='Ridgeline 24 · ERP '+pack.erp+' units / Channel '+pack.channel+' units / Difference '+pack.difference;
  const previous=new Set([...document.querySelectorAll('details[open]')].map(d=>d.id));
  const first=!byId('events');
  byId('tables').replaceChildren(element('h2','Transaction records'));
  for(const [key,title,columns] of groups) {
    const group=element('details','');group.id=key;group.open=first?key==='events':previous.has(key);group.append(element('summary',title+' ('+data[key].length+')'));
    if(data[key].length) {
      const scroll=element('div','');scroll.className='scroll';scroll.tabIndex=0;scroll.setAttribute('aria-label',title);scroll.setAttribute('role','region');
      const table=element('table','');const head=table.createTHead().insertRow();
      for(const col of columns) {const th=element('th',col.replaceAll('_',' '));th.scope='col';head.append(th);}
      const body=table.createTBody();
      for(const record of data[key]) {const row=body.insertRow();for(const col of columns)row.insertCell().textContent=record[col];}
      scroll.append(table);group.append(scroll);
    }else group.append(element('p','No records yet.'));
    byId('tables').append(group);
  }
}
async function refresh(action) {
  const buttons=[...document.querySelectorAll('[data-action]')];buttons.forEach(b=>b.disabled=true);
  try {
    const res=await fetch('/api/demo'+(action?'/'+action:''),action?{method:'POST',headers:{'X-Alpine-Demo':'1'}}:{cache:'no-store'});
    const data=await res.json();if(!res.ok)throw Error(data.detail||'Request failed');
    render(data);byId('status').textContent=action?'Ledger updated. '+(data.events[0]?.detail||'No pending work.'):'Ledger ready.';
  }catch(e){byId('status').textContent=e.message;}finally{buttons.forEach(b=>b.disabled=false);}
}
document.querySelector('.ops').addEventListener('click',event=>{if(event.target.dataset.action)refresh(event.target.dataset.action);});
refresh();
fetch('/health').then(r=>r.json()).then(s=>{byId('health').textContent='Connection health · database '+s.database+' · '+s.adapter+' channel';}).catch(()=>{byId('health').textContent='Health endpoint unavailable';});
