import socket,json,pathlib,sys
ROOT=pathlib.Path(__file__).parent

def request(p):
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(45);s.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps(p)+'\n').encode());return json.loads(s.makefile().readline())
if __name__=='__main__':
 windows=request({'action':'inspect_windows'})
 matches=[w for w in windows if (w.get('document') or {}).get('parentProjectUuid')=='fcdb968b44ed42aea16e526ed94a0932' and (w.get('document') or {}).get('uuid')=='8c7883d2e7a5118d']
 assert len(matches)==1,'Expected one target schematic connection'
 request({'action':'select_window','connection_id':matches[0]['connection_id']})
 try:
  code="const identity=await eda.dmt_SelectControl.getCurrentDocumentInfo(); if(identity?.parentProjectUuid!=='fcdb968b44ed42aea16e526ed94a0932'||identity.uuid!=='8c7883d2e7a5118d') throw Error('Wrong schematic');\n"+(ROOT/sys.argv[1]).read_text()
  r=request({'action':'execute','code':code});(ROOT/sys.argv[2]).write_text(json.dumps(r,ensure_ascii=False,indent=2));print({'type':r.get('type'),'error':r.get('error'),'file':sys.argv[2]})
 finally:request({'action':'select_window','connection_id':'7a38e7c7-d578-4cd5-9bfc-819d7eedfeab'})
