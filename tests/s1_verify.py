#!/usr/bin/env python3
"""S1 measurement for the existing admission lab. Python 3 standard library.

check: read-only readiness checks on LB1.
watch: read-only LB2 VIP observations.
run: stop LB1 nginx once, then start it; independent systemd recovery timer.
Evidence contains role aliases, actual timestamps and measurements, not addresses
or passwords. This is a process-failure experiment, not a VM power-off test.
"""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request

HOSTS = {'lb01': 'project-lb01-32223745', 'lb02': 'project-lb02-32223745'}
URLS = {'vip': 'http://192.168.50.100', 'lb02': 'http://192.168.50.11',
        'app01': 'http://192.168.50.20:8000', 'app02': 'http://192.168.50.21:8000'}
VIP = '192.168.50.100'
DEMO = {'application_no': '20260001', 'password': 'TestPass123!'}


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='microseconds')


def require_host(role, actual=None):
    actual = actual or socket.gethostname()
    if actual != HOSTS[role]:
        raise RuntimeError('Wrong host: execute this mode on ' + role)


def command(args, timeout=5):
    """No shell; never put secret input or command output into public evidence."""
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def service_active(name):
    return command(['systemctl', 'is-active', '--quiet', name], 3).returncode == 0


def local_vip():
    r = command(['ip', '-j', '-4', 'addr', 'show', 'dev', 'ens3'], 3)
    if r.returncode:
        raise RuntimeError('Cannot inspect ens3')
    return any(a.get('local') == VIP for item in json.loads(r.stdout)
               for a in item.get('addr_info', []))


def ntp_status():
    try:
        r = command(['timedatectl', 'show', '-p', 'NTPSynchronized', '--value'], 3)
        return r.stdout.strip() if r.returncode == 0 else 'unknown'
    except (OSError, subprocess.TimeoutExpired):
        return 'unknown'


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Ignore proxy environment variables for private lab requests.
CLIENT = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def http_probe(base, kind, target='vip', origin=None):
    start = time.monotonic()
    stamp = utc()
    suffix = '/api/results/lookup' if kind == 'lookup' else '/readyz'
    data = json.dumps(DEMO).encode() if kind == 'lookup' else None
    req = urllib.request.Request(base + suffix, data=data,
        headers={'Content-Type': 'application/json', 'Connection': 'close'},
        method='POST' if data is not None else 'GET')
    status = None; valid = False; node = None; cache = None; error = None
    try:
        with CLIENT.open(req, timeout=2) as response:
            status = response.status
            # Bound response reading; this service's small JSON fits easily.
            raw = response.read(16385)
            if len(raw) > 16384:
                raise ValueError('Response too large')
            body = json.loads(raw)
            cache = response.headers.get('X-Cache')
        if not isinstance(body, dict):
            raise ValueError('Object response required')
        server = body.get('server', '')
        if server == 'project-app01-32223745': node = 'app01'
        elif server == 'project-app02-32223745': node = 'app02'
        if kind == 'lookup':
            valid = (status == 200 and node is not None
                     and body.get('application_no') == DEMO['application_no']
                     and body.get('result') == 'accepted'
                     and body.get('waitlist_no') is None)
        else:
            valid = (status == 200 and node is not None
                     and body.get('status') == 'ready' and body.get('database') == 'ok')
        if not valid: error = 'response_contract'
    except urllib.error.HTTPError as exc:
        status = exc.code; error = 'http_status'
        exc.close()
    except Exception as exc:
        # Exception messages may contain IPs. Only retain the class.
        error = type(exc).__name__
    finish = time.monotonic()
    origin = start if origin is None else origin
    return {'utc_started': stamp, 'utc_completed': utc(), 'target': target,
            'kind': kind, 'start_s': round(start-origin, 6),
            'end_s': round(finish-origin, 6), 'duration_ms': round((finish-start)*1000, 3),
            'http_status': status, 'valid': valid, 'app': node,
            'cache': cache if cache in ('HIT','MISS','OFF','BYPASS') else None, 'error': error}


def preflight():
    require_host('lb01')
    checks = {'nginx_active': service_active('nginx'),
              'keepalived_active': service_active('keepalived'),
              'lb01_owns_vip': local_vip()}
    samples = []
    for target, kind in [('app01','ready'),('app02','ready'),('lb02','ready'),
                         ('vip','ready'),('vip','lookup')]:
        row = http_probe(URLS[target], kind, target)
        checks[target+'_'+kind] = row['valid']; samples.append(row)
    return {'mode': 'read_only_check', 'checked_at_utc': utc(), 'node': 'lb01',
            'ntp_synchronized': ntp_status(), 'checks': checks,
            'all_passed': all(checks.values()), 'probes': samples,
            'service_changes': False}


class Evidence:
    def __init__(self, label, role, root=None):
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,39}', label):
            raise ValueError('Label: lowercase letters, digits and hyphens, 1..40 chars')
        root = root or Path.home()/'project-evidence'/'s1'
        self.folder = Path(root)/label/role
        self.folder.mkdir(parents=True, mode=0o700, exist_ok=False)
        os.chmod(self.folder, 0o700)
        self.origin = time.monotonic(); self.lock = threading.RLock()
        self.rows = {'requests': [], 'events': [], 'states': []}
        self.handles = {k: (self.folder/(k+'.jsonl')).open('x', encoding='utf-8') for k in self.rows}
    def add(self, kind, row):
        with self.lock:
            self.rows[kind].append(row)
            self.handles[kind].write(json.dumps(row, ensure_ascii=False)+'\n')
            self.handles[kind].flush()
        return row
    def event(self, name, **values):
        row=self.add('events', {'utc': utc(), 'at_s': round(time.monotonic()-self.origin,6),
                                   'event': name, **values})
        print('[S1 '+row['utc']+'] '+name,flush=True)
        return row
    def state(self):
        self.add('states', {'utc': utc(), 'at_s': round(time.monotonic()-self.origin,6),
                            'owns_vip': local_vip(), 'nginx_active': service_active('nginx')})
    def write_json(self, name, data):
        with (self.folder/name).open('x', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2); f.write('\n')
    def close(self):
        for f in self.handles.values(): f.close()


class Operations:
    def __init__(self, label):
        self.unit = 'project-s1-restore-'+label+'-'+str(os.getpid())
    def arm(self):
        r = command(['sudo','-n','systemd-run','--quiet','--collect','--unit='+self.unit,
                     '--on-active=70s','--timer-property=AccuracySec=1s',
                     '/usr/bin/systemctl','start','nginx'], 8)
        if r.returncode or not service_active(self.unit+'.timer'):
            raise RuntimeError('Recovery timer was not verified; nginx was not stopped')
    def stop(self):
        r = command(['sudo','-n','systemctl','stop','nginx'], 8)
        if r.returncode or service_active('nginx'):
            raise RuntimeError('nginx stop did not confirm inactive')
    def start(self):
        r = command(['sudo','-n','systemctl','start','nginx'], 12)
        if r.returncode or not service_active('nginx'):
            raise RuntimeError('nginx start did not confirm active')
    def cancel_timer(self):
        # Called only after nginx start was verified. No persistent config is changed.
        r = command(['sudo','-n','systemctl','stop',self.unit+'.timer'], 4)
        if r.returncode: raise RuntimeError('Recovery timer cancellation not confirmed')


def fault_cycle(ops, log, wait, stop_at=20, start_at=60):
    needs_restore = False; armed = False; failure = None; restored = False
    try:
        if not wait(stop_at): return {'aborted_before_fault': True, 'restored': True, 'error': None}
        ops.arm(); armed = True; log.event('recovery_timer_armed', delay_seconds=70)
        needs_restore = True
        log.event('stop_requested')
        ops.stop()
        log.event('stop_confirmed')
        if not wait(start_at): raise RuntimeError('Cancelled during fault interval')
        log.event('start_requested')
        ops.start(); restored = True; needs_restore = False
        log.event('start_confirmed')
    except BaseException as exc:
        failure = type(exc).__name__; log.event('controller_error', error=failure)
    finally:
        if needs_restore:
            try:
                log.event('emergency_start_requested')
                ops.start(); restored = True
                log.event('emergency_start_confirmed')
            except BaseException as exc:
                log.event('emergency_start_failed', error=type(exc).__name__)
        if armed and restored:
            try: ops.cancel_timer(); log.event('recovery_timer_cancelled')
            except BaseException as exc:
                log.event('timer_cancel_failed', error=type(exc).__name__)
    return {'aborted_before_fault': False, 'restored': restored, 'error': failure,
            'recovery_timer_left_for_fallback': armed and not restored}


def percentile(values, fraction):
    if not values: return None
    values = sorted(values); q = (len(values)-1)*fraction
    lo = math.floor(q); hi = math.ceil(q)
    return round(values[lo]+(values[hi]-values[lo])*(q-lo), 3)


def summarize(rows, events, states):
    ev = {x['event']: x['at_s'] for x in events}
    stopped = ev.get('stop_confirmed'); start = ev.get('start_requested')
    first = stable = None; streak = []
    # Requests already in flight at stop confirmation cannot establish recovery.
    candidates = sorted((r for r in rows if r['kind']=='lookup'
                         and stopped is not None and r['start_s'] >= stopped
                         and start is not None and r['end_s'] < start), key=lambda r:r['start_s'])
    for r in candidates:
        if r['valid']:
            first = r['end_s'] if first is None else min(first,r['end_s'])
            streak.append(r['end_s'])
            if len(streak)>=3:
                observed=max(streak[-3:])
                stable=observed if stable is None else min(stable,observed)
        else: streak = []
    removed = next((s['at_s'] for s in states if stopped is not None
                    and s['at_s'] >= ev.get('stop_requested', stopped) and not s['owns_vip']), None)
    returned = next((s['at_s'] for s in states if removed is not None and start is not None
                     and s['at_s'] >= start and s['owns_vip']), None)
    def delta(end, begin): return None if end is None or begin is None else round(end-begin,6)
    phases = {}
    for kind in ['ready','lookup']:
        for phase in ['baseline','fault','recovery']:
            def selected(r):
                stop_request = ev.get('stop_requested', float('inf'))
                start_request = ev.get('start_requested', float('inf'))
                return ('baseline' if r['start_s'] < stop_request else
                        'fault' if r['start_s'] < start_request else 'recovery') == phase
            group = [r for r in rows if r['kind']==kind and selected(r)]
            phases[kind+'_'+phase] = {'issued':len(group),'valid':sum(r['valid'] for r in group),
                'failed':sum(not r['valid'] for r in group),
                'valid_rate':sum(r['valid'] for r in group)/len(group) if group else None,
                'p95_all_completed_ms':percentile([r['duration_ms'] for r in group], .95),
                'apps':sorted({r['app'] for r in group if r['app']})}
    recovery = delta(first,ev.get('stop_requested'))
    vip_return = delta(returned, ev.get('start_requested'))
    return {'phases': phases, 'stop_request_to_first_valid_lookup_seconds': recovery,
            'stop_confirmed_to_first_valid_lookup_seconds':delta(first,stopped),
            'stop_request_to_three_valid_lookup_observed_seconds':delta(stable,ev.get('stop_requested')),
            'stop_request_to_local_vip_absence_observed_seconds':delta(removed,ev.get('stop_requested')),
            'start_request_to_local_vip_return_observed_seconds':vip_return,
            'goals_set_before_run': {'first_valid_lookup_seconds':10,'local_vip_return_seconds':20},
            'lookup_recovery_goal_met': recovery is not None and recovery<=10,
            'local_vip_return_goal_met': vip_return is not None and vip_return<=20,
            'limits':['One-second nominal HTTP/state sampling; not an exact physical failure timestamp.',
                      'Same-host monotonic clock measures action-to-observed-response.',
                      'This tests nginx process stop/start, not LB VM loss or total-service disaster RTO.',
                      'Use the separate LB2 watch evidence to corroborate actual VIP ownership.']}


def run(label):
    report = preflight()
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    if not report['all_passed']: raise RuntimeError('Preflight failed; no services changed')
    if command(['sudo','-n','true'],3).returncode:
        raise RuntimeError('Run sudo -v first; no services changed')
    log = Evidence(label,'lb01')
    log.write_json('preflight.json',report)
    log.write_json('metadata.json', {'scope':'LB1 nginx process failure', 'label':label,
        'started_at_utc':utc(),'node':'lb01','script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'duration_seconds':120,'stop_at_seconds':20,'start_at_seconds':60,
        'probe_interval_seconds':1,'probe_timeout_seconds':2,
        'goals_set_before_run':{'first_valid_lookup_seconds':10,'local_vip_return_seconds':20},
        'observer_path':'LB1 -> service VIP -> active LB -> APP -> DATA',
        'notes':'Public demo account; no credentials or target addresses are written into evidence.'})
    cancelled = threading.Event(); result = {}; permits = threading.BoundedSemaphore(8)
    skipped = 0; run_error = None
    def wait(at):
        return not cancelled.wait(max(0,log.origin+at-time.monotonic()))
    def controller():
        result.update(fault_cycle(Operations(label),log,wait))
    def request_task(kind):
        try: log.add('requests',http_probe(URLS['vip'],kind,origin=log.origin))
        finally: permits.release()
    thread = threading.Thread(target=controller, name='nginx-fault-controller')
    thread.start()
    print('[S1] Running 120 seconds; nginx stop at 20s, start at 60s.',flush=True)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futures=[]; tick = 0
            while time.monotonic()-log.origin < 120:
                if cancelled.wait(max(0,log.origin+tick-time.monotonic())): break
                if time.monotonic()-log.origin >= 120: break
                for kind in ['ready','lookup']:
                    if permits.acquire(blocking=False): futures.append(pool.submit(request_task,kind))
                    else:
                        skipped += 1; log.event('probe_not_issued',kind=kind)
                try: log.state()
                except Exception as exc: log.event('state_read_failed',error=type(exc).__name__)
                next_tick = max(tick+1, math.floor(time.monotonic()-log.origin)+1)
                if next_tick>tick+1:
                    missed=2*(next_tick-tick-1);skipped+=missed
                    log.event('schedule_intervals_skipped',probes=missed)
                tick=next_tick
            for future in futures: future.result()
    except BaseException as exc:
        run_error = type(exc).__name__; log.event('observer_error',error=run_error)
    finally:
        cancelled.set(); thread.join(35)
        if thread.is_alive():
            log.event('controller_not_finished'); result['error']='ControllerNotFinished'
        summary = summarize(log.rows['requests'],log.rows['events'],log.rows['states'])
        try:
            active=service_active('nginx');vip_present=local_vip()
        except Exception as exc:
            active=vip_present=None;run_error=type(exc).__name__
        summary.update(completed_at_utc=utc(), controller=result, observer_error=run_error,
                       probes_not_issued=skipped,
                       final_nginx_active=active, final_lb01_owns_vip=vip_present)
        summary['experiment_completed'] = (run_error is None and result.get('error') is None
                                            and result.get('restored') is True and not thread.is_alive()
                                            and active is True and vip_present is True)
        log.write_json('summary.json',summary); log.close()
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
    print('Evidence:',log.folder,flush=True)
    return 0 if summary['experiment_completed'] else 2


def watch(label):
    require_host('lb02'); log=Evidence(label,'lb02'); error=None
    log.write_json('metadata.json',{'mode':'read_only_watch','node':'lb02','label':label,
        'started_at_utc':utc(),'duration_seconds':180,'ntp_synchronized':ntp_status(),
        'service_changes':False})
    print('LB2 observer READY; evidence:',log.folder,flush=True)
    try:
        for tick in range(180):
            time.sleep(max(0,log.origin+tick-time.monotonic())); log.state()
    except BaseException as exc: error=type(exc).__name__
    finally:
        states=log.rows['states']
        log.write_json('summary.json',{'completed_at_utc':utc(),'states':len(states),'error':error,
            'vip_present_samples':sum(s['owns_vip'] for s in states),'service_changes':False})
        log.close()
    return 0 if error is None else 2


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['check','watch','run'])
    parser.add_argument('--label',default='s1-r1')
    args=parser.parse_args()
    if args.mode=='check':
        report=preflight();print(json.dumps(report,ensure_ascii=False,indent=2))
        return 0 if report['all_passed'] else 2
    # Python's finally cleanup runs on normal SIGINT/SIGTERM. SIGKILL is handled
    # by the independent systemd timer once it was armed before the stop.
    def terminate(signum, frame): raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,terminate)
    return watch(args.label) if args.mode=='watch' else run(args.label)


if __name__=='__main__':
    try: raise SystemExit(main())
    except (Exception,KeyboardInterrupt) as exc:
        print('Stopped:',type(exc).__name__,str(exc) if isinstance(exc,RuntimeError) else '',flush=True)
        raise SystemExit(2)
