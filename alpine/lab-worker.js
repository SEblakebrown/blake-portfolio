let py;
async function start(){
 importScripts('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js');
 py=await loadPyodide();await py.loadPackage('sqlite3');
 for(const file of ['service/ledger.py','service/001.sql','catalog/shopify-products.csv']){
  const response=await fetch(file);if(!response.ok)throw Error('Could not load '+file);
  const dir='/alpine/'+file.split('/')[0];py.FS.mkdirTree(dir);py.FS.writeFile('/alpine/'+file,await response.text());
 }
 py.runPython("import sys, json\nsys.path.insert(0, '/alpine')\nfrom service.ledger import transaction, snapshot, demo_action\ndef run(action):\n    with transaction('/tmp/demo.db') as db:\n        if action: demo_action(db, action)\n        return json.dumps(snapshot(db))");
 postMessage(JSON.parse(py.globals.get('run')('')));
}
const ready=start().catch(()=>{postMessage({error:'Python or SQLite could not load. Check the connection and reload.',ready:false});throw Error('Initialization failed');});
onmessage=async ({data})=>{await ready;try{postMessage(JSON.parse(py.globals.get('run')(data)));}catch(e){postMessage({error:String(e.message).split('\n').filter(Boolean).pop(),ready:true});}};
