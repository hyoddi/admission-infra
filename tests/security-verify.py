#!/usr/bin/env python3
"""Consolidation of the recorded inline probes; no service configuration changes."""
import argparse
import datetime as dt
import json
import socket
import time
import urllib.request
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument('mode',choices=['allow','deny'])
args=parser.parse_args()
node=socket.gethostname()
report={'checked_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'node':node}
if args.mode=='allow':
    if node not in ['project-app01-32223745','project-app02-32223745']:
        raise SystemExit('APP host required')
    import psycopg
    import redis
    base=Path.home()/'project'
    try:
        with psycopg.connect(host='192.168.50.30',port=5432,dbname='project_db',user='project_app',
            passfile=str(base/'db.pgpass'),connect_timeout=3,options='-c statement_timeout=3000') as conn:
            report['postgresql']={'authenticated':True,'applicants':conn.execute('SELECT COUNT(*) FROM public.applicants').fetchone()[0]}
    except psycopg.Error as exc:
        report['postgresql']={'authenticated':False,'error_type':type(exc).__name__}
    try:
        r=redis.Redis(host='192.168.50.30',port=6379,password=(base/'.redis-password').read_text(),socket_connect_timeout=3,socket_timeout=3)
        report['redis']={'authenticated_ping':bool(r.ping())};r.close()
    except redis.RedisError as exc:
        report['redis']={'authenticated_ping':False,'error_type':type(exc).__name__}
    report['all_passed']=report['postgresql'].get('authenticated') is True and report['postgresql'].get('applicants')==1003 and report['redis'].get('authenticated_ping') is True
else:
    if node!='project-lb01-32223745':raise SystemExit('LB1 required')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def control():
        try:
            with opener.open('http://192.168.50.20:8000/readyz',timeout=5) as response:
                return response.status==200 and json.load(response).get('database')=='ok'
        except Exception:return False
    report['app_database_ready_before']=control();report['probes']=[]
    for port in [5432,6379]:
        row={'started_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'destination_port':port};started=time.perf_counter()
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
            sock.settimeout(3);sock.bind(('192.168.50.10',0));row['source_port']=sock.getsockname()[1]
            try:sock.connect(('192.168.50.30',port));row.update(tcp_connected=True,error_type=None)
            except OSError as exc:row.update(tcp_connected=False,error_type=type(exc).__name__,errno=exc.errno)
        row['duration_ms']=round((time.perf_counter()-started)*1000,3);report['probes'].append(row)
    report['app_database_ready_after']=control()
print(json.dumps(report,ensure_ascii=False,indent=2))
