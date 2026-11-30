const actions={failure:'Arm API failure',order:'Place order',duplicate:'Deliver duplicate',retry:'Retry failed sync',inventory:'Receive five packs',drift:'Introduce discrepancy',reconcile:'Reconcile inventory',fulfill:'Fulfill oldest order'};
const worker=new Worker('lab-worker.js');
const ui=id=>document.getElementById(id);
function busy(on){document.querySelectorAll('button').forEach(b=>b.disabled=on);}
for(const [action,label] of Object.entries(actions)){const b=document.createElement('button');b.textContent=label;b.disabled=true;b.onclick=()=>{busy(true);worker.postMessage(action);};ui('actions').append(b);}
worker.onerror=()=>{ui('status').textContent='Runtime unavailable. Open the case study to inspect the recorded run.';};
worker.onmessage=({data})=>{
 if(data.error){ui('status').textContent=data.error;busy(!data.ready);return;}
 const row=data.inventory.find(r=>r.sku==='AC-PACK');
 ui('status').textContent='Ledger ready. '+(data.events[0]?.detail||'Choose an operation.');
 ui('balance').textContent='ERP '+row.erp+' · Channel '+row.channel+' · Orders '+data.metrics.orders+' · Failed attempts '+data.metrics.failures+' · Successful syncs '+data.metrics.successes+' · Discrepancies '+data.metrics.discrepancies;
 ui('records').replaceChildren();
 for(const [key,title] of Object.entries({events:'Event and error history',queue:'Retry queue',orders:'Order history',validation:'SQL order reconciliation',inventory:'Inventory reconciliation'})){
 const d=document.createElement('details');d.open=key==='events';const s=document.createElement('summary');s.textContent=title+' ('+data[key].length+')';d.append(s);
 const container=document.createElement('div');container.className='scroll';const t=document.createElement('table');if(data[key].length){const keys=Object.keys(data[key][0]);const h=t.createTHead().insertRow();for(const k of keys){const th=document.createElement('th');th.scope='col';th.textContent=k;h.append(th);}const body=t.createTBody();for(const record of data[key]){const r=body.insertRow();for(const k of keys)r.insertCell().textContent=record[k];}}container.append(t);d.append(container);ui('records').append(d);
 } busy(false);
};
