"""Generate standalone and modular LaTeX result tables from indexed archives.

No experiment is launched. Historical-protocol values are marked V; partial
native repairs show individual repetitions and never form incomplete medians.
"""
from pathlib import Path
from collections import defaultdict,Counter
import argparse,datetime,gzip,hashlib,json,marshal,math,re,statistics as stats
import paper_results as data

ROOT=Path(__file__).resolve().parents[1]
REPAIR='native-reporting-repair-20261203-v1'
EXCLUDED_ALGORITHMS={'esa_sprk_RUST_EXACT_NOSIMD'}
SQUARE_ALIASES={'morton_3d':'morton','morton_plus_3d':'morton_plus'}
SQUARE_LABELS={'scan':'Scan (control)','morton':'Morton','morton_plus':'Morton (Plus)',
 'boost_linear':'Boost linear','boost_quadratic':'Boost quadratic','boost_rstar':r'Boost $R^*$',
 'cgal_range':'CGAL range tree','cgal_kd':'CGAL k-d','phtree':'PH-tree','pgm':'PGM',
 'psi_kd':'PSI k-d','psi_orth':'PSI orthant','psi_spac_z':'PSI SPAC (Z)',
 'psi_spac_h':'PSI SPAC (Hilbert)','lsi_linear':'libspatialindex linear',
 'lsi_quadratic':'libspatialindex quadratic','lsi_rstar':r'libspatialindex $R^*$',
 'lsi_str':'libspatialindex STR','thst_quadtree':'THST quadtree','thst_rtree':r'THST $R$-tree',
 'nanoflann':'nanoflann','pam':'PAM','pargeo':'ParGeo','pkd':'Pkd'}

def read(path):return json.loads(Path(path).read_text())
def key(row):return row['campaign'],row['case'],row['algorithm']
def native(row):return row.get('result') or row
def counts(row):
    value=native(row)
    return value.get('answers',value.get('m'))
def timed(row):
    value=native(row).get('query_seconds')
    return row.get('status') in ('success','incorrect','answer_count_mismatch') and isinstance(value,(int,float)) and math.isfinite(value) and value>0
def prefer_complete_history(records,historical,legacy=False):
    if sum(timed(r) for r in records)<3 and len(historical)==3 and all(timed(r) for r in historical):
        return historical,True
    return records,legacy

def historical_alternatives(sources, instance):
    """Keep complete final sets from one named source for the same catalogued input."""
    eligible = {}
    for source, wrappers in sources.items():
        if not source or source == 'unspecified' or set(wrappers) != {0, 1, 2}:
            continue
        records = [wrappers[i]['record'] for i in range(3)]
        if not all(timed(record) for record in records):
            continue
        for record in records:
            payload = native(record)
            if (record.get('dimension', instance['dimension']) != instance['dimension']
                    or payload.get('queries') != instance['queries']
                    or payload.get('n', instance['n']) != instance['n']
                    or (record.get('input_sha256') and instance.get('input_sha256')
                        and record['input_sha256'] != instance['input_sha256'])):
                break
        else:
            eligible[source] = wrappers
    return eligible
def ms(value):
    if value is None:return '--'
    amount=value*1000
    return r'$<0.001$' if 0<amount<0.0005 else f'{amount:.3f}'
def tex(value):return str(value).replace('\\',r'\textbackslash{}').replace('_',r'\_').replace('&',r'\&').replace('%',r'\%').replace('#',r'\#')
def flags(row,reference=None):
    result=set();status=str(row.get('status','')).lower();payload=native(row)
    if 'timeout' in status:result.add('T')
    if any(v in status for v in ('memory','oom')):result.add('M')
    if 'unsupported_dimension' in status:result.add('D')
    elif 'unsupported' in status:result.add('U')
    if 'screen' in status or status.startswith('skipped') and not any(v in status for v in ('timeout','error')):result.add('S')
    if any(v in status for v in ('error','crash','exception')):result.add('E')
    admission=' '.join(str(v) for k,v in row.items() if 'correct' in k or 'admission' in k).lower()
    if 'answer_count_mismatch' in status:result.add('B')
    if timed(row):
        if reference is None or counts(row) is None:result.add('R')
        elif counts(row)!=reference:result.add('C')
    if payload.get('failed_query',-1) is not None and payload.get('failed_query',-1)>=0:result.add('C')
    if 'incorrect' in status or any(v in admission for v in ('failed','excluded','wrong_output','incorrect')):result.add('F')
    if 'timeout' in admission:result.add('T')
    return result

def collect(root,geometry,cache_dir=None):
    cache=None
    if cache_dir is not None:
        sources={}
        paths=list((root/'config').rglob('*.json'))+[root/'campaigns/instances.json']
        paths += [p for p in (root/'campaigns').glob('*/*.json') if p.name in ('generation.json','disk-definition.json')]
        paths += [root/'tools'/name for name in ('paper_results.py','native_reporting_contracts.py','rebuild_run_index.py','measurement_bundles.py','retire_algorithm_data.py')]
        paths += [root/'tools/esa/run.py',root/'run_theater.py']
        paths += list((root/'config/reporting-contract-sources').glob('*'))
        paths += [p for p in (root/'measurements/selections').rglob('*') if p.is_file()]
        paths += list((root/'results/by-instance').rglob('repetition-*.json'))
        for index in (root/'measurements').glob('20*/index.json'):
            paths.append(index)
            for bundle in read(index).get('bundles',[]):paths += [index.parent/part['path'] for part in bundle.get('parts',[bundle])]
        for path in sorted(set(p for p in paths if p.is_file())):
            with path.open('rb') as stream:sources[path.relative_to(root).as_posix()]=hashlib.file_digest(stream,'sha256').hexdigest()
        sources['report_code']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        sources['excluded']=sorted(EXCLUDED_ALGORITHMS)
        fingerprint=hashlib.sha256(json.dumps(sources,sort_keys=True).encode()).hexdigest()
        cache=cache_dir/(geometry+'-'+fingerprint+'.json.gz')
        if cache.exists():
            stored=json.loads(gzip.decompress(cache.read_bytes()))
            return stored['catalog'],defaultdict(dict,{(c,case):value for c,case,value in stored['choices']})
    catalog=[r for r in read(root/'campaigns/instances.json') if not r.get('supplementary')]
    archive=data.observations(root,{r['campaign'] for r in catalog},geometry)
    current=data.load_selected(root,include_unsupported_records=True,archived_observations=archive)
    historical=data.load_selected(root,'historical',include_unsupported_records=True,archived_observations=archive) if geometry=='disk' else current
    selected={};old={}
    for dataset,target in ((current,selected),(historical,old)):
        for row in dataset['selected']:target.setdefault(key(row),[]).append(row['record'])
    pending=defaultdict(list)
    archived_sources=defaultdict(lambda:defaultdict(dict))
    instance_catalog={(r['campaign'],r['case']):r for r in catalog}
    for (c,case,a,source,rep),wrapper in archive.items():
        if source==REPAIR:pending[c,case,a].append(wrapper['record'])
        if geometry=='disk' and source!=REPAIR and timed(wrapper['record']):
            archived_sources[c,case,a][source][rep]=wrapper
    profiles=data.current_case_profiles(root,'current_native')
    current_map={key(r):r for r in current['summaries']}
    control_counts=defaultdict(lambda:defaultdict(set))
    for target in (old,selected):
        for (c,case,a),rr in target.items():
            if a not in ('scan','naive','brute_force'):continue
            for record in rr:
                total=counts(record)
                if timed(record) and isinstance(total,int) and total>=0:
                    control_counts[c,case][str(record['repetition'])].add(total)
    controls={case:{rep:next(iter(values)) for rep,values in by_rep.items() if len(values)==1}
              for case,by_rep in control_counts.items()}
    choices=defaultdict(dict)
    for identity,summary in current_map.items():
        c,case,a=identity;legacy=False
        if a in EXCLUDED_ALGORITHMS:continue
        rr=selected.get(identity,[])
        if geometry=='disk' and pending.get(identity):
            rr=sorted(pending[identity],key=lambda r:r['repetition'])
        elif summary['status']=='current_native_contract_gap':rr=old.get(identity,[]);legacy=bool(rr)
        rr,legacy=prefer_complete_history(rr,old.get(identity,[]),legacy)
        if not rr and identity not in profiles:continue
        provenance=None
        if geometry=='disk' and sum(map(timed,rr))<3:
            alternatives=historical_alternatives(archived_sources.get(identity,{}),instance_catalog[c,case])
            if alternatives:
                # The declared historical selection was exhausted above. Choose a stable
                # source name here without using the magnitude of any measured time.
                source=min(alternatives)
                wrappers=alternatives[source]
                rr=[wrappers[i]['record'] for i in range(3)]
                legacy=True
                provenance=dict(campaign=c,case=case,algorithm=a,source=source,
                                eligible_sources=sorted(alternatives),
                                records=[dict(wrappers[i]['source'],repetition=i,
                                              recorded_input_sha256=rr[i].get('input_sha256')) for i in range(3)])
        family=SQUARE_ALIASES.get(a,a) if geometry=='square' else summary['family']
        unsupported=not summary.get('native_dimension_supported',True) or profiles.get(identity,{}).get('unsupported_dimension',False)
        value=dict(algorithm=a,records=rr,legacy=legacy,unsupported=unsupported,reference=controls.get((c,case)),historical_alternative=provenance)
        previous=choices[c,case].get(family)
        if previous is not None:
            if previous['unsupported'] and not unsupported:choices[c,case][family]=value
            elif unsupported and not previous['unsupported']:continue
            elif not previous['records'] and rr:choices[c,case][family]=value
            elif previous['records'] and not rr:continue
            else:raise ValueError('Two measured variants need distinct table labels: '+str((c,case,family)))
        else:choices[c,case][family]=value
    if cache is not None:
        cache.parent.mkdir(parents=True,exist_ok=True)
        stored=dict(catalog=catalog,choices=[[c,case,value] for (c,case),value in choices.items()])
        cache.write_bytes(gzip.compress(json.dumps(stored).encode(),compresslevel=1,mtime=0))
    return catalog,choices

def table_rows(instances,choices,ids):
    families=set().union(*(choices[i['campaign'],i['case']] for i in instances));result=[]
    for family in families:
        if family not in ids:raise ValueError('Missing stable implementation label: '+family)
        row=dict(family=family,id=ids[family],flags=set(),runs=0,required=3*len(instances),notes=[],legacy=False)
        qm=[];bm=[]
        for instance in instances:
            choice=choices[instance['campaign'],instance['case']].get(family)
            if choice is None:row['flags'].add('N');row['notes'].append((instance,'no selected record'));continue
            rr=sorted(choice['records'],key=lambda r:r.get('repetition',-1));successful=[r for r in rr if timed(r)]
            row['runs']+=len(successful);row['legacy']|=choice['legacy']
            if choice['legacy']:row['flags'].add('V')
            if choice['unsupported']:row['flags'].add('D')
            for record in rr:
                references=choice['reference'] or {}
                row['flags'].update(flags(record,references.get(str(record.get('repetition')))))
            if len(rr)<3 and not choice['unsupported']:row['flags'].add('P' if rr else 'N')
            builds=[native(r).get('build_seconds') for r in rr if timed(r) or (isinstance(native(r).get('build_seconds'),(int,float)) and native(r)['build_seconds']>0)]
            if len(builds)==3 and all(isinstance(b,(int,float)) and math.isfinite(b) and b>=0 for b in builds):bm.append(stats.median(builds))
            if len(successful)==3:
                qm.append(stats.median(native(r)['query_seconds'] for r in successful))
                available_build=stats.median(builds) if len(builds)==3 and all(isinstance(b,(int,float)) and math.isfinite(b) and b>=0 for b in builds) else None
                row['notes'].append((instance,'median '+ms(qm[-1])+'/'+ms(available_build)))
            if len(successful)!=3:
                notes=[]
                for record in rr:
                    payload=native(record)
                    if timed(record):notes.append('r'+str(record.get('repetition','?'))+': '+ms(payload['query_seconds'])+'/'+ms(payload.get('build_seconds')))
                    else:
                        detail=tex(record.get('status','unknown'))
                        build=payload.get('build_seconds')
                        if isinstance(build,(int,float)) and math.isfinite(build) and build>0:detail+='; construction '+ms(build)
                        notes.append('r'+str(record.get('repetition','?'))+': '+detail)
                row['notes'].append((instance,', '.join(notes) if notes else ('unsupported dimension' if choice['unsupported'] else 'no selected record')))
        row['query']=stats.median(qm) if len(qm)==len(instances) else None
        row['build']=stats.median(bm) if len(bm)==len(instances) else None
        row['group']=(1 if row['legacy'] else 0)+(2 if row['query'] is None else 0)
        result.append(row)
    return sorted(result,key=lambda r:(r['group'],r['query'] if r['query'] is not None else float('inf'),r['id']))

def render_table(template,rows,geometry):
    prefix=template['prefix']
    if geometry=='square':
        note=' The corresponding equal-volume axis-aligned square/cube queries are used after the documented input conversion.'
        prefix=prefix.replace(r'}\label{',note+r'}\label{',1)
    body=[prefix,r'\begingroup\small\renewcommand{\arraystretch}{0.95}\begin{tabular*}{\linewidth}{@{}l@{\extracolsep{\fill}}rrrl@{}}'+'\n',
          r'\toprule Implementation & Query (ms) & Construction (ms) & Runs & Flags\\\midrule'+'\n']
    previous=0
    for row in rows:
        if row['group']!=previous:
            label={1:'Historical reporting protocol (V)',2:'Partial or nonnumeric current outcomes',3:'Partial or nonnumeric historical outcomes (V)'}[row['group']]
            body.append(r'\midrule\multicolumn{5}{@{}l}{\textit{'+label+r'}}\\'+'\n');previous=row['group']
        f=''.join(c for c in 'CBRFTEMDUSPNV' if c in row['flags'])
        body.append(r'\result{'+str(row['id'])+'}{'+ms(row['query'])+'}{'+ms(row['build'])+'}{'+str(row['runs'])+'/'+str(row['required'])+'}{'+f+'}\n')
    body.append(r'\bottomrule\end{tabular*}\endgroup'+'\n')
    partial=[r for r in rows if (r['query'] is None or r['build'] is None) and r['notes']]
    if partial:
        body.append(r'\par\smallskip\begingroup\footnotesize\sloppy\noindent\textbf{Available query/construction timings (ms).} Raw repetition IDs are preserved.'+'\n')
        for row in partial:
            parts=[]
            for instance,note in row['notes']:
                label='seed '+str(instance.get('parameters',{}).get('seed',instance['input_instance'])) if len(row['notes'])>1 else ''
                parts.append((tex(label)+': ' if label else '')+note)
            body.append(r'\par\noindent\impl{'+str(row['id'])+'}: '+'; '.join(parts)+'.\n')
        body.append(r'\par\endgroup'+'\n')
    return ''.join(body)

def generate(root,output,modular=None,cache_dir=None):
    geometry=read(root/'config/benchmark.json')['geometry'];schema=read(root/'docs/result-table-templates.json')
    catalog,choices=collect(root,geometry,cache_dir);groups=defaultdict(list)
    for instance in catalog:groups[instance['campaign'],instance['suite'],instance['parameter_configuration']].append(instance)
    ids=schema['family_ids'];labels=schema['implementation_tex_labels']
    labels={i:label for i,label in labels.items() if int(i)!=51}
    if geometry=='square':
        families=list(dict.fromkeys(SQUARE_ALIASES.get(a,a) for a in data.square_backends(root)))
        ids={a:j+1 for j,a in enumerate(families)}
        labels={str(ids[a]):SQUARE_LABELS.get(a,next((v for k,v in schema['implementation_tex_labels'].items() if a.startswith('indexicon_') and schema['family_ids'].get(a)==int(k)),tex(a))) for a in families}
    snapshots=[]
    for p in (root/'measurements').glob('20*/capture.json'):
        value=read(p)
        if isinstance(value.get('captured_unix'),(int,float)):snapshots.append((value['captured_unix'],p.parent.name))
    captured,snapshot=max(snapshots)
    stamp=datetime.datetime.fromtimestamp(captured,datetime.timezone.utc).strftime('%d %B %Y, %H:%M UTC')
    title='Euclidean distance reporting' if geometry=='disk' else 'Square and cube reporting'
    preamble=r'''\documentclass[10pt,a4paper]{article}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage[margin=18mm]{geometry}
\usepackage{booktabs,caption,hyperref}
\captionsetup[table]{hypcap=false,position=top,labelfont=bf,labelsep=period,justification=raggedright,singlelinecheck=false,skip=7pt}
\hypersetup{hidelinks,pdfauthor={},pdftitle={Reporting benchmark results}}
\setlength{\parindent}{0pt}
\newcommand{\impl}[1]{\csname impl#1\endcsname}
\newcommand{\result}[5]{\impl{#1} & #2 & #3 & #4 & #5\\}
\newcommand{\entryname}[2]{\expandafter\def\csname impl#1\endcsname{#2}}
'''
    preamble+=''.join(r'\entryname{'+str(i)+'}{'+label+'}\n' for i,label in sorted(labels.items(),key=lambda x:int(x[0])))
    intro=r'\begin{document}\pdfbookmark[0]{Results}{results}'+'\n'+r'{\LARGE\bfseries '+title+r'}\\[3pt]'+'\n'+r'{\Large Results by parameter configuration}\par\medskip'+'\n'
    intro+=f'Data snapshot: {stamp}. This report covers {len(schema["templates"])} parameter configurations and {len(catalog)} input instances. Added configurations have five seed instances; imported configurations retain their original instance identifiers.\n\n'
    intro+=r'''For each implementation and input instance, we take the median construction and total-query times over three final timed repetitions. Following the existing table convention, a five-seed configuration shows the median of those five instance medians separately for construction and queries. Times are milliseconds, rounded only for display; query time covers the complete batch of $m$ queries. Rows are ordered by unrounded query time within each protocol group.

\medskip
The Runs column counts final repetitions with numeric query timings. Its denominator is the three or fifteen timings required for a configuration median, not a claim that every physical attempt occurred. A partial set never forms a median. Individual available query/construction timings are listed below incomplete rows. A value shown as $<0.001$ is positive; missing values are shown as --.

\medskip
\textbf{Flags.} C marks a row whose answer count differs from the exact scan on the same instance and repetition, or whose native payload identifies a failed query. B marks an archived batch disagreement, which can include rows that matched the scan. R marks a timed repetition lacking a comparable count or an unambiguous scan reference. F marks failed or excluded correctness admission. T denotes a timeout or timeout-related skip, E an error, M a memory limit, D an unsupported dimension, U an unsupported input, S a screening skip, P missing repetitions, and N a missing instance record.

\medskip
\textbf{Protocol versions.} V marks historical-protocol values. They describe the earlier benchmark and appear in a separate group; they are not current-native head-to-head results. When the current version lacks three numeric query timings and a complete historical result is available, we show that historical result. Partial results are shown only when no complete historical result is available. Every input-instance median uses a single selected source version. Screening and repeated captures are not extra final repetitions.

\medskip
The tables read the published indexed archives and declared current profiles. The manifest identifies additional historical sources by campaign, case, implementation and repetition. Some older runs lack an input hash. The latest timestamped capture is:
\par\noindent\texttt{'''+tex(snapshot)+r'''}.
\par
\bigskip
'''
    blocks=[];summary=[];campaigns=[]
    for template in schema['templates']:
        identity=tuple(template['key']);instances=sorted(groups[identity],key=lambda i:i['input_instance'])
        rows=table_rows(instances,choices,ids)
        if not rows:raise ValueError('Empty configuration table: '+str(identity))
        if len({r['id'] for r in rows})!=len(rows):raise ValueError('Distinct measured algorithms share a label: '+str(identity))
        block=render_table(template,rows,geometry);blocks.append(block)
        summary.append(dict(number=template['number'],key=list(identity),rows=len(rows),timed_rows=sum(r['query'] is not None for r in rows),
                            historical_rows=sum(r['legacy'] for r in rows),partial_rows=sum(r['query'] is None for r in rows)))
        if modular:
            p=modular/template['file'];p.parent.mkdir(parents=True,exist_ok=True);p.write_text(block)
        if not campaigns or campaigns[-1]['name']!=identity[0]:campaigns.append(dict(name=identity[0],first=template['number'],last=template['number'],configs=1,instances=len(instances)))
        else:campaigns[-1].update(last=template['number'],configs=campaigns[-1]['configs']+1,instances=campaigns[-1]['instances']+len(instances))
    campaign_labels={'static':'2D static synthetic','Static3D':'3D static synthetic','GeographyLarge':'Planar geographic',
        'input_scaling':'2D input scaling','input_scaling_3d':'3D input scaling','radius_scaling':'2D radius scaling','radius_scaling_3d':'3D radius scaling',
        '2D_ESA_geographical':'ESA geographic data (2D)','2D_ESA_uniform_points':'ESA uniform points (2D)',
        '2D_ESA_graph_embeddings':'ESA graph embeddings (2D)','ESA_uniform_points':r'ESA uniform points ($d\geq3$)',
        'ESA_graph_embeddings':r'ESA graph embeddings ($d\geq3$)','ESA_clustering':'ESA clustering','ESA_high_dimensional':'ESA high-dimensional data'}
    listing=r'{\large\bfseries Campaigns}\par\smallskip\begin{tabular}{@{}lrrr@{}}\toprule Campaign & Configurations & Input instances & Tables\\\midrule'+'\n'
    for c in campaigns:
        listing+=r'\hyperlink{config'+str(c['first'])+'}{'+campaign_labels.get(c['name'],tex(c['name']))+'} & '+str(c['configs'])+' & '+str(c['instances'])+' & '+str(c['first'])+'--'+str(c['last'])+r'\\'+'\n'
    listing+=r'\bottomrule\end{tabular}'+'\n'
    source=preamble+intro+listing+''.join(blocks)+r'\end{document}'+'\n'
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(source)
    if modular:
        loader=r'\IfFileExists{results-tables/static/001-normal-normal-k1.tex}{\def\resultdir{results-tables/}}{\def\resultdir{}}\newcommand{\loadresult}[1]{\input{\resultdir#1}}'+'\n'
        (modular/'main.tex').write_text(preamble+loader+intro+listing+''.join(r'\loadresult{'+t['file']+'}\n' for t in schema['templates'])+r'\end{document}'+'\n')
    alternatives=[v['historical_alternative'] for rows in choices.values() for v in rows.values() if v.get('historical_alternative')]
    manifest=dict(geometry=geometry,snapshot=snapshot,captured_utc=stamp,parameter_configurations=len(summary),input_instances=len(catalog),historical_alternatives=sorted(alternatives,key=key),
                  tables=summary,tex_sha256=hashlib.sha256(source.encode()).hexdigest(),
                  current_profiles_sha256=hashlib.sha256((root/'config/current-result-profiles.json').read_bytes()).hexdigest() if (root/'config/current-result-profiles.json').exists() else None,
                  generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (root/'docs/results-report-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k not in ('tables','historical_alternatives')}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=ROOT/'results.tex');p.add_argument('--modular',type=Path)
    p.add_argument('--cache-dir',type=Path,help='Optional source-fingerprinted reporting-data cache; never a benchmark cache')
    a=p.parse_args();generate(ROOT,a.output,a.modular,a.cache_dir)
