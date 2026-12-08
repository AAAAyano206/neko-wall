#!/usr/bin/env python3
"""每日项目巡检：拉 GitHub 仓库的 CI 状态与更新情况，生成日报页面。

用法: python3 patrol.py
输出: /var/www/neko-projects/reports/index.html（另有按日期存档的副本）
"""
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

OWNER = 'AAAAyano206'
BASE = os.path.dirname(os.path.abspath(__file__))
PAT_FILE = os.path.join(BASE, 'pat')
OUT_DIR = '/var/www/neko-projects/reports'
API = 'https://api.github.com'
TZ = timezone(timedelta(hours=8))
STALE_DAYS = 30

CSS = '''
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system, "SF Pro", "PingFang SC", "Microsoft YaHei", sans-serif;
  background: #0b0d12; color: #e8eaf0; min-height: 100vh; -webkit-font-smoothing: antialiased; }
body::before { content: ""; position: fixed; inset: 0; z-index: -1; pointer-events: none;
  background: radial-gradient(1200px 600px at 20% -10%, rgba(139,124,246,.14), transparent 60%),
              radial-gradient(900px 500px at 90% 0%, rgba(79,209,197,.10), transparent 60%); }
.wrap { max-width: 1100px; margin: 0 auto; padding: 48px 24px 72px; }
.eyebrow { color: #8b7cf6; letter-spacing: .18em; font-size: 12px; font-weight: 700; text-transform: uppercase; }
h1 { font-size: clamp(26px, 4vw, 38px); margin: 12px 0 8px; letter-spacing: -.02em; }
.sub { color: #8b93a7; font-size: 14px; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 26px 0 30px; }
.stat { background: #151922; border: 1px solid #232834; border-radius: 14px; padding: 14px 16px; }
.stat b { display: block; font-size: 24px; letter-spacing: -.02em; }
.stat span { color: #8b93a7; font-size: 12.5px; }
.ok { color: #4ade80; } .bad { color: #f87171; } .warn { color: #fbbf24; } .dim { color: #6b7280; }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
th { text-align: left; color: #8b93a7; font-weight: 600; font-size: 12px; letter-spacing: .06em;
  text-transform: uppercase; padding: 10px 12px; border-bottom: 1px solid #232834; }
td { padding: 11px 12px; border-bottom: 1px solid #1a1f2b; vertical-align: middle; }
tr:hover td { background: rgba(255,255,255,.02); }
td a { color: #a5b4fc; text-decoration: none; } td a:hover { text-decoration: underline; }
.pill { display: inline-block; font-size: 11.5px; padding: 2px 9px; border-radius: 999px; }
.p-success { background: rgba(74,222,128,.12); color: #4ade80; }
.p-failure { background: rgba(248,113,113,.14); color: #f87171; }
.p-running { background: rgba(251,191,36,.14); color: #fbbf24; }
.p-none { background: rgba(148,163,184,.12); color: #94a3b8; }
.p-error { background: rgba(249,115,22,.14); color: #fb923c; }
.days { color: #8b93a7; } .days.stale { color: #f87171; font-weight: 600; }
footer { margin-top: 48px; color: #5b6273; font-size: 12.5px; text-align: center; line-height: 1.9; }
.foot-links a { color: #8b7cf6; text-decoration: none; }
@media (max-width: 640px) { th:nth-child(4), td:nth-child(4) { display: none; } }
'''


def now():
    return datetime.now(TZ)


def load_token():
    try:
        with open(PAT_FILE, encoding='utf-8') as f:
            return f.read().strip()
    except FileNotFoundError:
        return ''


def api(path, tok, retries=3):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(API + path, headers={
                'Authorization': f'Bearer {tok}' if tok else '',
                'Accept': 'application/vnd.github+json',
                'User-Agent': 'neko-patrol',
            })
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (403, 429) and i < retries - 1:
                time.sleep(5 * (i + 1))
                continue
            raise
        except Exception as e:
            last = e
            if i < retries - 1:
                time.sleep(3 * (i + 1))
                continue
            raise
    raise last


def parse_days(pushed):
    if not pushed:
        return 9999
    try:
        dt = datetime.fromisoformat(pushed.replace('Z', '+00:00'))
        return max(0, (now() - dt.astimezone(TZ)).days)
    except Exception:
        return 9999


def ci_state(owner, name, tok, remaining):
    """返回 (state, detail, remaining)。"""
    if remaining < 2:
        return 'skip', '限速跳过', remaining
    try:
        d = api(f'/repos/{owner}/{name}/actions/runs?per_page=1', tok)
        remaining -= 1
        runs = d.get('workflow_runs') or []
        if not runs:
            return 'none', '无 workflow', remaining
        run = runs[0]
        name_ = run.get('name') or 'workflow'
        if run.get('status') in ('queued', 'in_progress'):
            return 'running', f'{name_} 运行中', remaining
        concl = run.get('conclusion') or 'unknown'
        if concl == 'success':
            return 'success', f'{name_} 通过', remaining
        if concl in ('failure', 'timed_out'):
            return 'failure', f'{name_} {concl}', remaining
        return 'other', f'{name_} {concl}', remaining
    except Exception as e:
        return 'error', str(e)[:60], remaining


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    tok = load_token()
    repos = [r for r in api(f'/users/{OWNER}/repos?per_page=100&sort=updated', tok)
             if not r.get('archived') and r['name'] != OWNER]
    try:
        rl = api('/rate_limit', tok)
        remaining = rl.get('resources', {}).get('core', {}).get('remaining', 60)
    except Exception:
        remaining = 60

    stats = {'success': 0, 'failure': 0, 'running': 0, 'none': 0, 'other': 0, 'error': 0, 'skip': 0}
    rows = []
    for r in repos:
        name = r['name']
        state, detail, remaining = ci_state(OWNER, name, tok, remaining)
        stats[state] = stats.get(state, 0) + 1
        days = parse_days(r.get('pushed_at'))
        rows.append({
            'name': name,
            'state': state,
            'detail': detail,
            'days': days,
            'issues': r.get('open_issues_count', 0),
            'url': r.get('html_url') or f'https://github.com/{OWNER}/{name}',
        })

    # 异常优先：CI 失败 > 超 30 天未更新 > 其余
    def order(x):
        return (0 if x['state'] == 'failure' else 1 if x['days'] >= STALE_DAYS else 2, -x['days'])

    rows.sort(key=order)
    stale = sum(1 for x in rows if x['days'] >= STALE_DAYS)
    total = len(rows)
    fails = [x for x in rows if x['state'] == 'failure']

    pill = {
        'success': ('p-success', '通过'), 'failure': ('p-failure', '失败'),
        'running': ('p-running', '运行中'), 'none': ('p-none', '无 CI'),
        'other': ('p-none', '其他'), 'error': ('p-error', '查询失败'),
        'skip': ('p-none', '跳过'),
    }
    trs = []
    for x in rows:
        cls, label = pill.get(x['state'], ('p-none', x['state']))
        dcls = 'stale' if x['days'] >= STALE_DAYS else ''
        dd = '—' if x['days'] >= 9999 else f'{x["days"]} 天'
        trs.append(f'''<tr>
  <td><a href="{x['url']}" target="_blank" rel="noopener">{x['name']}</a></td>
  <td><span class="pill {cls}" title="{x['detail']}">{label}</span></td>
  <td class="days {dcls}">{dd}</td>
  <td class="days">{x['issues']}</td>
</tr>''')

    t = now()
    date_str = t.strftime('%Y-%m-%d')
    time_str = t.strftime('%Y-%m-%d %H:%M')
    fail_names = '、'.join(x['name'] for x in fails) or '无'

    html = f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>项目巡检日报 · {date_str}</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
<div class="eyebrow">ᓚᘏᗢ &nbsp;Daily Patrol · 项目巡检日志</div>
<h1>{date_str} 项目巡检</h1>
<p class="sub">生成于 {time_str}（北京时间）· 数据来自 GitHub API · 共 {total} 个仓库</p>
<div class="cards">
  <div class="stat"><b>{total}</b><span>仓库总数</span></div>
  <div class="stat"><b class="ok">{stats['success']}</b><span>CI 通过</span></div>
  <div class="stat"><b class="bad">{stats['failure']}</b><span>CI 失败</span></div>
  <div class="stat"><b class="dim">{stats['none'] + stats['other'] + stats['skip']}</b><span>无 CI / 未查</span></div>
  <div class="stat"><b class="warn">{stale}</b><span>≥ {STALE_DAYS} 天未动</span></div>
</div>
<table>
<thead><tr><th>仓库</th><th>最新 CI</th><th>最后更新</th><th>Issues</th></tr></thead>
<tbody>
{chr(10).join(trs)}
</tbody>
</table>
<footer>
  <div>CI 失败：{fail_names}</div>
  <div class="foot-links"><a href="/">← 返回项目墙</a> · <a href="https://github.com/{OWNER}" target="_blank" rel="noopener">github.com/{OWNER}</a></div>
</footer>
</div>
</body>
</html>
'''
    with open(os.path.join(OUT_DIR, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(html)
    with open(os.path.join(OUT_DIR, f'{date_str}.html'), 'w', encoding='utf-8') as f:
        f.write(html)
    print(f'[{time_str}] 巡检完成: {total} 仓库, CI 失败 {len(fails)}, ≥{STALE_DAYS}天未动 {stale}')


if __name__ == '__main__':
    main()
