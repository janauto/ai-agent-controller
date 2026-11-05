"""Use the already-proven editor source/save path; preserve failed library API attempts."""
import json
from pathlib import Path
from prepare_r5_wire_libraries import records, serialize

P=Path(__file__).resolve().parents[1]
LIB='97be4eb72ce146b1b2c83b2b56b91851'
original=json.loads((P/'snapshots/r5-copied-library-sources.json').read_text())['result']
for label,kind in [('wire-symbol','Symbol'),('wire-h','Footprint'),('wire-v','Footprint')]:
    rows=records((P/f'sources/r5-{label}.native.txt').read_text())
    uuid=rows[0][1]['uuid']
    if kind=='Footprint':
        base=records(original['horizontal' if label=='wire-h' else 'vertical'])
        client=next(h['client'] for h,b in base if h['type']=='PAD')
        for h,b in rows:
            if h['type']=='POLY':h['client']=client
        placeholders=[r for r in base if r[0]['type']=='ELE_PLACEHOLDER']
        rows=rows[:1]+placeholders+rows[1:]
    source=serialize(rows)
    (P/f'sources/r5-{label}-editor-v2.native.txt').write_text(source)
    code=f"const lib={json.dumps(LIB)},uuid={json.dumps(uuid)};\n"
    code+=f"const source={json.dumps(source,ensure_ascii=False)};\n"
    code+=f"const tab=await eda.lib_{kind}.openInEditor(uuid,lib);await eda.dmt_EditorControl.activateDocument(tab);\n"
    code+="try {\n const currentLibrary=await eda.dmt_SelectControl.getCurrentDocumentInfo();\n"
    code+=" if(currentLibrary.uuid!==uuid||currentLibrary.parentLibraryUuid!==lib)throw Error('Wrong private library document');\n"
    code+=" const before=await eda.sys_FileManager.getDocumentSource();\n"
    code+=" if(!await eda.sys_FileManager.setDocumentSource(source))throw Error('Editor source update rejected');\n"
    code+=f" if(!await eda.{'sch' if kind=='Symbol' else 'pcb'}_Document.save())throw Error('Library editor save failed');\n"
    code+=" const after=await eda.sys_FileManager.getDocumentSource();\n"
    code+=" const rows=after.split('\\n').filter(x=>x.includes('||')).map(x=>{const [a,b]=x.split('||');return [JSON.parse(a),JSON.parse(b.replace(/\\|$/,''))];});\n"
    code+=f" const primitives=rows.filter(x=>x[0].type==='{ 'PIN' if kind=='Symbol' else 'PAD'}');\n"
    code+=" if(primitives.length!==2)throw Error('Expected exactly two terminals after editor save');\n"
    if kind=='Footprint':
        code+=" if(primitives.some(x=>Math.abs(x[1].defaultPad.width*.0254-1.5)>.00001||Math.abs(x[1].defaultPad.height*.0254-2)>.00001))throw Error('Wire pad geometry did not persist');\n"
        code+=" if(rows.some(x=>x[0].type==='FILL'&&x[1].layerId===7))throw Error('Old stencil shapes remain');\n"
    code+=" await eda.dmt_EditorControl.closeDocument(tab);\n return {uuid,before,after,primitives,verified:true};\n"
    code+="} finally {await eda.dmt_EditorControl.activateDocument('502319e8b5256f52@fcdb968b44ed42aea16e526ed94a0932');}\n"
    (P/f'scripts/update-r5-{label}-via-editor.js').write_text(code)
print('Prepared guarded editor/save scripts, preserving prior failed library API scripts.')
