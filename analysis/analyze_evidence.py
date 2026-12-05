#!/usr/bin/env python3
"""Audit the supplied S1/S2 evidence and draw figures without rerunning services."""
import argparse
import collections
import csv
import datetime as dt
import hashlib
import json
import math
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]


def stamp(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()


def close(a, b, tolerance=1e-5):
    assert math.isclose(a, b, abs_tol=tolerance, rel_tol=1e-9), (a, b)


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def csv_write(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def korean_font():
    # The local Noto TTC also has JP/SC/TC faces: select the KR face explicitly.
    from fontTools.ttLib import TTCollection
    source = Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    if source.exists():
        cache = Path(tempfile.gettempdir()) / 'admission-s1-s2-fonts'
        cache.mkdir(parents=True, exist_ok=True)
        target = cache / 'NotoSansCJK-KR.otf'
        if not target.exists():
            collection = TTCollection(source)
            face = next(f for f in collection.fonts if 'KR' in f['name'].getBestFamilyName())
            face.save(target)
        font_manager.fontManager.addfont(str(target))
        return font_manager.FontProperties(fname=target).get_name()
    return 'DejaVu Sans'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('raw', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    raw, out = args.raw.resolve(), args.output.resolve()
    figures = out / 'figures'
    figures.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        'font.family': korean_font(), 'font.size': 10, 'axes.titlesize': 11,
        'axes.titleweight': 'bold', 'axes.labelsize': 10,
        'xtick.labelsize': 8.5, 'ytick.labelsize': 9,
        'axes.unicode_minus': False, 'svg.fonttype': 'path',
        'axes.spines.top': False, 'axes.spines.right': False,
        'savefig.facecolor': 'white', 'figure.facecolor': 'white',
    })
    s2, metric_rows, curves, raw_manifest = [], [], {}, []
    for path in sorted(raw.rglob('*')):
        if path.is_file():
            raw_manifest.append({'path': str(path.relative_to(raw)), 'bytes': path.stat().st_size,
                                 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    hashes = collections.defaultdict(set)
    expected_nodes = ['app01', 'app02', 'data01', 'lb01', 'lb02']
    for folder in sorted((raw / 's2-verify').iterdir()):
        run = read(folder / 'run.json')
        summary = read(folder / 'summary.json')
        metrics = summary['metrics']
        points = collections.defaultdict(list)
        for row in lines(folder / 'timeseries.json'):
            if row['type'] == 'Point':
                points[row['metric']].append(row['data'])
        request_points = points['http_req_duration']
        durations = [r['value'] for r in request_points]
        peak = [r['value'] for r in request_points if r['tags']['phase'] == 'peak']
        assert len(durations) == metrics['http_reqs']['count'] == 995
        assert len(peak) == 600
        close(float(np.quantile(durations, .95)), metrics['http_req_duration']['p(95)'])
        close(float(np.mean(durations)), metrics['http_req_duration']['avg'])
        close(float(np.quantile(peak, .95)), metrics['http_req_duration{phase:peak}']['p(95)'])
        close(float(np.mean(peak)), metrics['http_req_duration{phase:peak}']['avg'])
        for name in ['http_req_failed', 'lookup_errors']:
            assert len(points[name]) == 995
            close(float(np.mean([r['value'] for r in points[name]])), metrics[name]['value'])
            assert all(r['value'] == 0 for r in points[name])
        assert metrics['dropped_iterations']['count'] == 0
        assert sum(r['value'] for r in points.get('dropped_iterations', [])) == 0
        assert metrics['checks']['passes'] == 1990 and metrics['checks']['fails'] == 0
        assert sum(r['value'] for r in points['checks']) == 1990
        assert len(points['checks']) == 1990
        for name in ['cache_hits', 'cache_misses', 'cache_bypasses', 'cache_off']:
            close(sum(r['value'] for r in points[name]), metrics[name]['count'])
        assert metrics['cache_hits']['count'] + metrics['cache_misses']['count'] == 995
        assert metrics['cache_off']['count'] == metrics['cache_bypasses']['count'] == 0
        for name in ['lookup.js', 's2-growth.js']:
            digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
            hashes[name].add(digest)
            recorded = read(folder / 'script-hashes.json')
            match = [r for r in recorded if Path(r['Path'].replace('\\', '/')).name == name]
            assert len(match) == 1 and match[0]['Hash'].lower() == digest
        assert run['k6_exit_code'] == 0
        if 'metrics_errors' in run:
            assert not run['metrics_errors'] and not run['execution_error'] and not run['postflight_error']
            assert len(run['metrics_saved']) == 4
        start, end = stamp(run['started_at_utc']), stamp(run['ended_at_utc'])
        case = {'label': folder.name, 'active_apps': 1 if '-app1-' in folder.name else 2,
                'round': int(folder.name[-1]), 'started_at_utc': run['started_at_utc'],
                'ended_at_utc': run['ended_at_utc'], 'requests': len(durations), 'peak_requests': len(peak),
                'mean_ms': float(np.mean(durations)), 'p95_ms': float(np.quantile(durations, .95)),
                'peak_mean_ms': float(np.mean(peak)), 'peak_p95_ms': float(np.quantile(peak, .95)),
                'max_ms': max(durations), 'http_errors': 0, 'lookup_errors': 0, 'dropped': 0,
                'cache_hits': metrics['cache_hits']['count'], 'cache_misses': metrics['cache_misses']['count'],
                'cache_hit_percent': metrics['cache_hits']['count'] / len(durations) * 100,
                'phase_counts': dict(collections.Counter(r['tags']['phase'] for r in request_points)),
                'k6_exit_code': run['k6_exit_code'], 'script_hashes_verified': True,
                'resource_samples_per_series': {}, 'resources': {},
                'idle_wait_recorded': run.get('minimum_idle_wait_seconds'),
                'preflight_routing_recorded': run.get('observed_servers_before'),
                'postflight_routing_recorded': run.get('observed_servers_after')}
        series = {}
        for name in ['cpu_percent', 'memory_used_percent', 'memory_available_bytes', 'up']:
            doc = read(folder / f'{name}.json')
            assert doc['status'] == 'success' and doc['data']['resultType'] == 'matrix'
            entries = doc['data']['result']
            assert sorted(r['metric']['node'] for r in entries) == expected_nodes
            series[name] = {}
            for entry in entries:
                node = entry['metric']['node']
                values = [(float(t), float(v)) for t, v in entry['values']]
                assert len(values) == 49
                assert all(math.isfinite(t) and math.isfinite(v) for t, v in values)
                assert all(b[0] - a[0] == 5 for a, b in zip(values, values[1:]))
                if name == 'up': assert all(v == 1 for _, v in values)
                elif name != 'memory_available_bytes': assert all(0 <= v <= 100 for _, v in values)
                series[name][node] = values
                case['resource_samples_per_series'][name] = len(values)
                within = [v for t, v in values if start <= t <= end]
                assert within
                stats = {'window_min': min(v for _, v in values), 'window_max': max(v for _, v in values),
                         'run_min': min(within), 'run_max': max(within), 'run_sample_mean': float(np.mean(within))}
                case['resources'].setdefault(node, {})[name] = stats
                for t, v in values:
                    metric_rows.append({'trial': folder.name, 'metric': name, 'node': node,
                                        'timestamp_utc': dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat(),
                                        'seconds_from_command_start': round(t - start, 6), 'value': v})
            case[f'{name}_range_utc'] = [dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat()
                                                 for t in [entries[0]['values'][0][0], entries[0]['values'][-1][0]]]
        curves[folder.name] = (start, series, points)
        s2.append(case)
    assert len(s2) == 4
    assert all(len(hashes[name]) == 1 for name in hashes)
    s1, s1_plot_data = [], []
    for trial in ['s1-r1', 's1-r2']:
        folder = raw / 's1-verify' / trial
        meta = read(folder / 'lb01/metadata.json')
        summary = read(folder / 'lb01/summary.json')
        requests = lines(folder / 'lb01/requests.jsonl')
        events = lines(folder / 'lb01/events.jsonl')
        states1 = lines(folder / 'lb01/states.jsonl')
        states2 = lines(folder / 'lb02/states.jsonl')
        watch = read(folder / 'lb02/summary.json')
        ev = {r['event']: r['at_s'] for r in events}
        assert len(requests) == 240 and len(states1) == 120 and len(states2) == watch['states'] == 180
        assert sum(s['owns_vip'] for s in states2) == watch['vip_present_samples']
        assert watch['error'] is None and watch['service_changes'] is False
        groups = {}
        for kind in ['ready', 'lookup']:
            for phase in ['baseline', 'fault', 'recovery']:
                rows = [r for r in requests if r['kind'] == kind and
                        ('baseline' if r['start_s'] < ev['stop_requested'] else
                         'fault' if r['start_s'] < ev['start_requested'] else 'recovery') == phase]
                published = summary['phases'][f'{kind}_{phase}']
                values = {'issued': len(rows), 'valid': sum(r['valid'] for r in rows),
                          'failed': sum(not r['valid'] for r in rows)}
                for key, value in values.items(): assert value == published[key]
                close(round(float(np.quantile([r['duration_ms'] for r in rows], .95)), 3),
                      published['p95_all_completed_ms'])
                groups[f'{kind}_{phase}'] = values
        eligible = sorted([r for r in requests if r['kind'] == 'lookup' and
                           r['start_s'] >= ev['stop_confirmed'] and r['end_s'] < ev['start_requested']],
                          key=lambda r: r['start_s'])
        first = min(r['end_s'] for r in eligible if r['valid'])
        streak = min(max(r['end_s'] for r in eligible[i:i + 3]) for i in range(len(eligible) - 2)
                     if all(r['valid'] for r in eligible[i:i + 3]))
        absent = min(s['at_s'] for s in states1 if s['at_s'] >= ev['stop_requested'] and not s['owns_vip'])
        returned = min(s['at_s'] for s in states1 if s['at_s'] >= ev['start_requested'] and s['owns_vip'])
        computed = {'stop_request_to_first_valid_lookup_seconds': first - ev['stop_requested'],
                    'stop_confirmed_to_first_valid_lookup_seconds': first - ev['stop_confirmed'],
                    'stop_request_to_three_valid_lookup_observed_seconds': streak - ev['stop_requested'],
                    'stop_request_to_local_vip_absence_observed_seconds': absent - ev['stop_requested'],
                    'start_request_to_local_vip_return_observed_seconds': returned - ev['start_requested']}
        for key, value in computed.items(): close(value, summary[key], 1.1e-6)
        assert computed['stop_request_to_first_valid_lookup_seconds'] <= meta['goals_set_before_run']['first_valid_lookup_seconds']
        assert computed['start_request_to_local_vip_return_observed_seconds'] <= meta['goals_set_before_run']['local_vip_return_seconds']
        assert summary['experiment_completed'] and summary['final_nginx_active'] and summary['final_lb01_owns_vip']
        assert summary['probes_not_issued'] == 0 and summary['observer_error'] is None
        transitions, previous = [], None
        for row in states2:
            if row['owns_vip'] != previous:
                transitions.append({'utc': row['utc'], 'owns_vip': row['owns_vip']})
                previous = row['owns_vip']
        failures = [r for r in requests if not r['valid']]
        s1.append({'trial': trial, 'phases': groups, 'timings': computed,
                   'lookup_failures': sum(r['kind'] == 'lookup' for r in failures),
                   'ready_failures': sum(r['kind'] == 'ready' for r in failures),
                   'failure_details': failures, 'lb02_transitions': transitions,
                   'lb02_vip_present_samples': watch['vip_present_samples'], 'goals_met': True,
                   'script_sha256': meta['script_sha256']})
        s1_plot_data.append((trial, meta, requests, events, states1, states2))
    assert s1[0]['script_sha256'] == s1[1]['script_sha256']
    audit = {'status': 'passed', 'scope': 'supplied raw files only; no service operations executed',
             's2_requests_verified': sum(r['requests'] for r in s2), 's2_peak_requests_verified': sum(r['peak_requests'] for r in s2),
             's1_http_probes_verified': 480, 'resource_values_verified': len(metric_rows),
             'checks': ['raw k6 durations reproduce overall/peak means and p95',
                        'raw error rates, checks, cache counters and dropped iterations match summaries',
                        'all four trials use byte-identical k6 scripts and recorded SHA256 values match',
                        'four resource series files per trial contain all five nodes on a five-second grid',
                        'all 980 recorded node-exporter up samples equal one',
                        'S1 phase counts, p95 values and recovery timings recomputed from requests/events/states',
                        'S1 independent LB2 observations and sample counts match watch summaries'],
             'script_sha256': {name: next(iter(values)) for name, values in hashes.items()}, 's1': s1, 's2': s2}
    save_json(out / 'audit.json', audit)
    save_json(out / 'raw-manifest.json', raw_manifest)
    csv_write(out / 'resource-series.csv', metric_rows)
    simple_rows = [{k: r[k] for k in ['label', 'active_apps', 'round', 'requests', 'peak_requests', 'mean_ms',
                   'p95_ms', 'peak_mean_ms', 'peak_p95_ms', 'max_ms', 'http_errors', 'dropped', 'cache_hit_percent']}
                   for r in s2]
    csv_write(out / 's2-results.csv', simple_rows)

    node_colors = {'app01': '#145785', 'app02': '#b55224', 'data01': '#2f7642', 'lb01': '#555555', 'lb02': '#7a5793'}
    node_style = {'app01': '-', 'app02': '-', 'data01': '-', 'lb01': '--', 'lb02': ':'}

    def save_figure(fig, name):
        fig.savefig(figures / f'{name}.png', dpi=300)
        fig.savefig(figures / f'{name}.svg')
        plt.close(fig)

    for metric, name, ylabel, ymax in [
        ('cpu_percent', 'S2-cpu-comparison', 'CPU 사용률 (%)', 100),
        ('memory_used_percent', 'S2-memory-comparison', '메모리 사용률 (%)', 30)]:
        fig, axes = plt.subplots(2, 2, figsize=(7.1, 6.3), sharex=True, sharey=True)
        for ax, case in zip(axes.flat, s2):
            start, series, _ = curves[case['label']]
            ax.axvspan(31, 91, color='#dedede', alpha=.55, zorder=0)
            for node in expected_nodes:
                values = series[metric][node]
                ax.plot([t - start for t, v in values], [v for t, v in values],
                        color=node_colors[node], linestyle=node_style[node], linewidth=1.55 if node.startswith('app') else 1.1)
            ax.axvline(0, color='black', linewidth=.7, alpha=.5)
            ax.set_title(f"APP {case['active_apps']}대 처리 · {case['round']}차", pad=8)
            ax.set_xlim(-65, 185)
            ax.set_ylim(0, ymax)
            ax.set_xticks([-60, 0, 60, 120, 180])
            ax.grid(axis='y', color='#e0e0e0', linewidth=.6)
        handles = [Line2D([], [], color=node_colors[n], linestyle=node_style[n], label=n) for n in expected_nodes]
        handles.append(Patch(facecolor='#dedede', label='명목 피크 구간'))
        fig.legend(handles=handles, loc='upper center', bbox_to_anchor=(.5, .985), ncol=3, frameon=False, fontsize=9)
        fig.supxlabel('실행 명령 후 경과 시간 (초)', y=.105, fontsize=10)
        fig.supylabel(ylabel, x=.015, fontsize=10)
        footer = ('CPU: 최근 1분 평균 · 표본 간격 5초 · 측정값을 연결했으며 추가 평활화 없음' if metric == 'cpu_percent' else
                  '메모리: 100 × (1 − MemAvailable / MemTotal) · 모든 패널의 세로축 0~30%')
        fig.text(.5, .059, footer, ha='center', fontsize=8)
        fig.text(.5, .029, '0초는 run.json 실행 명령 시각. 회색은 명목 31~91초이며 실제 시작 지연이 포함될 수 있음.', ha='center', fontsize=7.6)
        fig.subplots_adjust(left=.115, right=.98, top=.85, bottom=.19, hspace=.32, wspace=.13)
        save_figure(fig, name)

    fig, ax = plt.subplots(figsize=(7.1, 4.2))
    x = np.arange(4)
    for shift, key, color, label in [(-.19, 'p95_ms', '#555555', '전체 p95'), (.19, 'peak_p95_ms', '#145785', '피크 p95')]:
        bars = ax.bar(x + shift, [r[key] for r in s2], width=.34, color=color, label=label)
        ax.bar_label(bars, labels=[f'{r[key]:.2f}' for r in s2], fontsize=8, padding=4)
    ax.axhline(2000, color='#a52b24', linestyle='--', linewidth=1.2, label='SLO: 2,000ms 이하')
    ax.set_ylim(0, 2250)
    ax.set_ylabel('HTTP 응답 시간 (ms)')
    ax.set_xticks(x, [f"APP {r['active_apps']}대\n{r['round']}차" for r in s2])
    ax.set_axisbelow(True)
    ax.grid(axis='y', color='#e0e0e0', linewidth=.6)
    ax.legend(loc='upper center', bbox_to_anchor=(.5, 1.16), ncol=3, frameon=False, fontsize=9)
    fig.text(.5, .04, '각 회차 995건 / 피크 600건 · 모든 회차 HTTP 오류, 조회 검증 오류, 누락 0건', ha='center', fontsize=8.5)
    fig.subplots_adjust(left=.13, right=.98, top=.81, bottom=.21)
    save_figure(fig, 'S2-p95-comparison')

    fig, axes = plt.subplots(2, 1, figsize=(7.1, 5.8), sharex=True)
    for ax, entry, verified in zip(axes, s1_plot_data, s1):
        trial, meta, requests, events, states1, states2 = entry
        ev = {e['event']: e['at_s'] for e in events}
        origin_utc = stamp(meta['started_at_utc'])
        for states, y, color, is_lb2 in [(states1, 3, '#145785', False), (states2, 2, '#b55224', True)]:
            values = [(stamp(s['utc']) - origin_utc if is_lb2 else s['at_s'], s['owns_vip']) for s in states]
            spans = [(max(0, a), min(120, b) - max(0, a)) for (a, own), (b, _) in zip(values, values[1:])
                     if own and min(120, b) > max(0, a)]
            ax.broken_barh(spans, (y - .16, .32), facecolors=color, edgecolors=color, linewidth=0)
        for valid, y, color, marker in [(True, 1, '#333333', '.'), (False, 0, '#b62222', 'x')]:
            rs = [r for r in requests if r['kind'] == 'lookup' and r['valid'] == valid]
            ax.scatter([r['start_s'] for r in rs], [y] * len(rs), color=color, marker=marker,
                       s=12 if valid else 38, linewidths=1.3, zorder=4)
        ax.axvline(ev['stop_requested'], color='black', linestyle='--', linewidth=1)
        ax.axvline(ev['start_requested'], color='black', linestyle=':', linewidth=1)
        ax.set_title(f"{trial}: 첫 정상 조회 {verified['timings']['stop_request_to_first_valid_lookup_seconds']:.2f}초 / "
                     f"LB1 VIP 복귀 {verified['timings']['start_request_to_local_vip_return_observed_seconds']:.2f}초", fontsize=10, pad=9)
        ax.set_yticks([0, 1, 2, 3], ['조회 실패', '조회 정상', 'LB2 VIP', 'LB1 VIP'])
        ax.set_ylim(-.45, 3.5)
        ax.set_xlim(0, 120)
        ax.grid(axis='x', color='#e5e5e5', linewidth=.6)
    axes[-1].set_xlabel('LB1 실험 시작 후 경과 시간 (초)')
    legend = [Line2D([], [], color='black', linestyle='--', label='Nginx 중지 요청 (약 20초)'),
              Line2D([], [], color='black', linestyle=':', label='Nginx 시작 요청 (약 60초)')]
    fig.legend(handles=legend, loc='upper center', bbox_to_anchor=(.55, .99), ncol=2, frameon=False, fontsize=9)
    fig.text(.5, .055, '조회 점은 요청 시작 시각. 제목의 지연은 LB1 단조시계로 계산한 관측값.', ha='center', fontsize=8)
    fig.text(.5, .025, 'LB2 띠는 UTC로 정렬한 별도 관측이며, 호스트 간 시각 차이로 정확한 전환 지연을 계산하지 않음.', ha='center', fontsize=7.7)
    fig.subplots_adjust(left=.16, right=.98, top=.86, bottom=.18, hspace=.5)
    save_figure(fig, 'S1-failover-timeline')
    print(json.dumps({'audit': 'passed', 's2_requests': audit['s2_requests_verified'],
                      'resource_values': len(metric_rows), 'figures': sorted(p.name for p in figures.iterdir())}, ensure_ascii=False))


if __name__ == '__main__':
    main()
