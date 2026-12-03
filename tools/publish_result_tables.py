"""Split the compiled supplement into one PDF and LaTeX fragment per configuration.

Requires pypdf==6.12.2. Run after compiling results.tex twice; --aux must
identify that compilation's results.aux. No measurements are recomputed.
"""
from pathlib import Path
import argparse,hashlib,json,re
from io import BytesIO
from pypdf import PdfReader,PdfWriter

ROOT=Path(__file__).resolve().parents[1]

def publish(root,aux):
    source=(root/'results.tex').read_text(encoding='utf-8')
    schema=json.loads((root/'docs/result-table-templates.json').read_text())
    report=json.loads((root/'docs/results-report-manifest.json').read_text())
    assert hashlib.sha256(source.encode()).hexdigest()==report['tex_sha256']
    assert not re.search(r'\\(?:entryname|result|impl)\{51\}|compiler.only|NOSIMD',source,re.I)
    templates=schema['templates'];assert len(templates)==report['parameter_configurations']==427
    labels={int(k):int(v) for k,v in re.findall(r'\\newlabel\{tab:config-(\d+)\}\{\{[^}]*\}\{(\d+)\}',aux.read_text())}
    assert set(labels)=={t['number'] for t in templates}
    pdf=PdfReader(BytesIO((root/'results.pdf').read_bytes()),strict=True)
    locations=[source.index(t['prefix']) for t in templates]
    assert locations==sorted(locations) and len(set(locations))==427
    output=root/'results-tables';output.mkdir(exist_ok=True)
    lines=['# Results tables for all 427 parameter configurations','',
        '[Open the combined PDF](../results.pdf) | [Combined editable LaTeX](../results.tex)','',
        'All 427 formatted tables are included in this download. Select a configuration below to open its PDF without installing or running the benchmark. Each PDF is an exact page extract of the combined supplement, including any continuation page. The adjacent LaTeX link opens its editable table fragment; the shared macros are in the combined source.','',
        'The combined PDF begins with the timing aggregation, status-flag legend and protocol definitions. Complete historical results replace partial reruns when available and remain marked V. Compiler-only SPRK is excluded.','',
        'Data snapshot: '+report['captured_utc']+'.','']
    manifest=[];campaign=None
    for j,t in enumerate(templates):
        number=t['number'];start=labels[number]-1
        end=labels[templates[j+1]['number']]-1 if j+1<len(templates) else len(pdf.pages)
        assert 0<=start<end<=len(pdf.pages)
        block=source[locations[j]:locations[j+1] if j+1<len(locations) else source.index(r'\end{document}')]
        assert len(re.findall(r'\\label\{tab:config-\d+\}',block))==1
        tex=output/t['file'];tex.parent.mkdir(parents=True,exist_ok=True);tex.write_text(block,encoding='utf-8')
        target=tex.with_suffix('.pdf');writer=PdfWriter()
        for page in pdf.pages[start:end]:writer.add_page(page)
        writer.add_metadata({'/Title':f'Configuration {number}: '+', '.join(t['key']),'/Author':''})
        packed=BytesIO();writer.write(packed);target.write_bytes(packed.getvalue())
        check=PdfReader(BytesIO(packed.getvalue()),strict=True);assert len(check.pages)==end-start
        for offset,page in enumerate(check.pages):
            assert page.get_contents().get_data()==pdf.pages[start+offset].get_contents().get_data()
        text=check.pages[0].extract_text()
        assert re.search(r'T\s*able\s+'+str(number)+r'\.',text),number
        assert not re.search(r'SPRK.{0,60}compiler.only|NOSIMD',text,re.I|re.S)
        if campaign!=t['key'][0]:
            campaign=t['key'][0]
            lines += ['## '+campaign,'','| Table | Suite | Parameter configuration | Formatted table | Editable source |','|---:|---|---|---|---|']
        relative=target.relative_to(output).as_posix();editable=tex.relative_to(output).as_posix()
        lines += [f"| {number} | `{t['key'][1]}` | `{t['key'][2]}` | [PDF]({relative}) | [LaTeX]({editable}) |"]
        if j+1==len(templates) or templates[j+1]['key'][0]!=campaign:lines.append('')
        manifest.append(dict(number=number,key=t['key'],pdf=relative,tex=editable,
            combined_pdf_pages=list(range(start+1,end+1)),pdf_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
            tex_sha256=hashlib.sha256(tex.read_bytes()).hexdigest()))
    lines += ['## Regenerate the individual files','',
        'Compile the combined source twice, then split its pages using its matching auxiliary file. This requires `pypdf==6.12.2` only for regeneration; viewing the published PDFs needs no dependencies.','',
        '```sh','python3 -m pip install pypdf==6.12.2',
        'python3 tools/publish_result_tables.py --aux results.aux','```','']
    (output/'README.md').write_text('\n'.join(lines),encoding='utf-8')
    payload=dict(snapshot=report['snapshot'],combined_pdf_sha256=hashlib.sha256((root/'results.pdf').read_bytes()).hexdigest(),
        combined_tex_sha256=report['tex_sha256'],configuration_count=len(manifest),tables=manifest)
    (output/'manifest.json').write_text(json.dumps(payload,indent=2)+'\n')
    print(json.dumps(dict(configuration_count=len(manifest),total_pdf_bytes=sum((output/r['pdf']).stat().st_size for r in manifest),
        combined_pages=len(pdf.pages),table_pages=sum(len(r['combined_pdf_pages']) for r in manifest))),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--aux',required=True,type=Path)
    publish(ROOT,p.parse_args().aux)
