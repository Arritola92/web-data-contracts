"""Validate candidate records without coercion, repair, or silent acceptance."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from bs4 import BeautifulSoup
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry
from referencing.exceptions import NoSuchResource
from capture import read_json, read_bytes, output_dir, dump, digest, capture_one, MAX_PAGES

def adapt_html(html, source_url):
    soup = BeautifulSoup(html, 'html.parser')
    rows = soup.select('article.record')
    if not rows or len(rows) > 100:
        raise ValueError('adapter requires between 1 and 100 article.record elements')
    candidates=[]
    for index,row in enumerate(rows,1):
        record={}
        for field in ('id','title','category','capacity','retired_at'):
            node=row.select_one('[data-field="'+field+'"]')
            if node is None:
                continue
            value=node.get_text(' ',strip=True)
            if field == 'capacity':
                # Explicit adapter rule only; malformed numeric text stays a string.
                value=int(value) if value.isascii() and value.isdecimal() else value
            if field == 'retired_at' and node.get('data-null') == 'true':
                value=None
            record[field]=value
        candidates.append({'record':record, 'provenance':{'source_url':source_url,
                           'row':index,'adapter':'article.record-v1'}})
    return candidates

def deny_retrieval(uri):
    raise NoSuchResource(ref=uri)

def validate_records(candidates, schema):
    # Keep the checker offline even when a schema is edited locally.
    stack=[schema]
    while stack:
        node=stack.pop()
        if isinstance(node,dict):
            for key in ('$ref','$dynamicRef'):
                ref=node.get(key)
                if isinstance(ref,str) and not ref.startswith('#'):
                    raise ValueError('external schema references are disabled')
            stack.extend(node.values())
        elif isinstance(node,list): stack.extend(node)
    Draft202012Validator.check_schema(schema)
    validator=Draft202012Validator(schema,format_checker=FormatChecker(),registry=Registry(retrieve=deny_retrieval))
    accepted=[]; rejected=[]
    if not isinstance(candidates,list) or not 1 <= len(candidates) <= 100:
        raise ValueError('provide between 1 and 100 candidate envelopes')
    for index,envelope in enumerate(candidates,1):
        if not isinstance(envelope,dict) or 'record' not in envelope or not isinstance(envelope.get('provenance'),dict):
            rejected.append({'index':index,'candidate':envelope,'errors':[{'path':'/','validator':'envelope','message':'record and provenance object required'}]})
            continue
        errors=sorted(validator.iter_errors(envelope['record']),key=lambda e:(str(list(e.path)),e.message))
        detail=[{'path':'/'+ '/'.join(str(p) for p in e.path),'validator':e.validator,'message':e.message} for e in errors]
        if detail:
            rejected.append({'index':index,'candidate':envelope,'errors':detail})
        else:
            accepted.append(envelope)
    return {'accepted':accepted,'rejected':rejected,'summary':{'candidates':len(candidates),
            'accepted':len(accepted),'rejected':len(rejected)},'status':'review' if rejected else 'pass'}

def run(manifest_path,schema_path,outpath):
    manifest_path=Path(manifest_path)
    manifest=read_json(manifest_path)
    pages=manifest.get('pages')
    if not isinstance(pages,list) or not 1 <= len(pages) <= MAX_PAGES:
        raise ValueError('manifest must have 1 to 10 pages')
    from capture import safe_file, accepted_state
    candidates=[]; withheld=[]
    for page in pages:
        if not accepted_state(page.get('task_status'),page.get('success'),page.get('http_status'),page.get('truncated')):
            withheld.append({'source_url':page.get('url'),'reason':'observation is failed, unknown, or truncated'})
            continue
        try:
            body=read_bytes(safe_file(manifest_path.parent,page['html']))
            records=adapt_html(body.decode('utf-8',errors='strict'),page['url'])
            for r in records:
                r['provenance']['html_sha256']=digest(body)
            candidates.extend(records)
        except (OSError,KeyError,ValueError) as exc:
            withheld.append({'source_url':page.get('url'),'reason':str(exc)})
    report=validate_records(candidates,read_json(schema_path)) if candidates else {'accepted':[], 'rejected':[], 'summary':{'candidates':0,'accepted':0,'rejected':0},'status':'review'}
    report.update(withheld_pages=withheld,schema_sha256=digest(read_bytes(schema_path)),origin=manifest.get('origin','unspecified'))
    if withheld: report['status']='review'
    out=output_dir(outpath)
    dump(out/'report.json',report)
    dump(out/'accepted.json',report['accepted'])
    dump(out/'rejected.json',report['rejected'])
    lines=['# Contract validation report','',f"Status: {report['status']}",'',f"Candidates: {report['summary']['candidates']}; accepted: {len(report['accepted'])}; rejected: {len(report['rejected'])}; withheld pages: {len(withheld)}.",'','Rejected records retain their original candidate and JSON Schema errors.']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='command',required=True)
    for command in ('validate','demo'):
        x=s.add_parser(command); x.add_argument('--manifest',default='fixtures/manifest.json'); x.add_argument('--schema',default='record.schema.json'); x.add_argument('--out',required=True)
    x=s.add_parser('collect'); x.add_argument('--url',required=True); x.add_argument('--out',required=True)
    a=p.parse_args()
    if a.command=='collect':
        r=capture_one(a.url,a.out,['html'])
        page={k:r.get(k) for k in ('url','task_status','success','http_status','truncated')}
        page['html']=r['files'].get('html',{}).get('path','missing.html')
        dump(Path(a.out)/'manifest.json',{'origin':'nstdata-collection','pages':[page]})
        print(r['status']); return 0 if r['status']=='accepted-observation' else 2
    r=run(a.manifest,a.schema,a.out); print(json.dumps(r['summary'],sort_keys=True))
    return 0 if a.command=='demo' or r['status']=='pass' else 2
if __name__=='__main__': raise SystemExit(main())
