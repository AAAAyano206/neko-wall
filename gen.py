#!/usr/bin/env python3
"""AAAAyano206 项目墙生成器：拉 GitHub 仓库列表，生成静态页面。

用法:
    python3 gen.py                      # 拉 GitHub API，生成到 out/
    python3 gen.py --out build          # 指定输出目录
    python3 gen.py --repos repos.json   # 离线：用本地仓库 JSON
    python3 gen.py --previews <dir>     # 指定封面图目录
"""
import argparse
import html
import json
import os
import shutil
import urllib.request

USER = 'AAAAyano206'
API = f'https://api.github.com/users/{USER}/repos?per_page=100&sort=updated'
PROFILE = {USER}

LANG_COLORS = {
    'Python': '#3572A5', 'TypeScript': '#3178c6', 'Rust': '#dea584',
    'JavaScript': '#f1e05a', 'C++': '#f34b7d', 'Shell': '#89e051',
    'HTML': '#e34c26', 'CSS': '#563d7c',
}
PALETTES = [
    ('#1e1b4b', '#4c1d95'), ('#0f2e2a', '#115e59'), ('#2a1a2e', '#701a75'),
    ('#1a2332', '#1e3a8a'), ('#2b1d12', '#7c2d12'), ('#1f1a12', '#78350f'),
]

CSS = '''
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: -apple-system, "SF Pro", "PingFang SC", "Microsoft YaHei", sans-serif;
  background: #0b0d12; color: #e8eaf0; min-height: 100vh;
  -webkit-font-smoothing: antialiased;
}
body::before {
  content: ""; position: fixed; inset: 0; z-index: -1; pointer-events: none;
  background: radial-gradient(1200px 600px at 20% -10%, rgba(139,124,246,.14), transparent 60%),
              radial-gradient(900px 500px at 90% 0%, rgba(79,209,197,.10), transparent 60%);
}
.wrap { max-width: 1240px; margin: 0 auto; padding: 56px 24px 80px; }
.eyebrow { color: #8b7cf6; letter-spacing: .18em; font-size: 12px; font-weight: 700; text-transform: uppercase; }
h1 { font-size: clamp(30px, 5vw, 46px); margin: 12px 0 10px; letter-spacing: -.02em; line-height: 1.15; }
h1 span { color: #8b7cf6; }
.sub { color: #8b93a7; font-size: 15px; }
.stats { display: flex; gap: 10px; flex-wrap: wrap; margin: 22px 0 0; }
.chip { background: rgba(255,255,255,.04); border: 1px solid #232834; border-radius: 999px; padding: 6px 13px; font-size: 12.5px; color: #aeb5c6; }
.chip b { color: #e8eaf0; font-weight: 650; }
.search { margin: 26px 0 30px; }
.search input { width: 100%; max-width: 400px; background: #151922; border: 1px solid #232834; border-radius: 12px; padding: 11px 14px; color: #e8eaf0; font-size: 14px; outline: none; transition: border-color .15s, box-shadow .15s; }
.search input:focus { border-color: #8b7cf6; box-shadow: 0 0 0 3px rgba(139,124,246,.15); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 18px; }
.card { background: #151922; border: 1px solid #232834; border-radius: 16px; overflow: hidden; text-decoration: none; color: inherit; transition: transform .18s, border-color .18s, box-shadow .18s; }
.card:hover { transform: translateY(-3px); border-color: #3a4152; box-shadow: 0 14px 36px rgba(0,0,0,.45); }
.cover { aspect-ratio: 16 / 9; overflow: hidden; position: relative; background: #10131a; }
.cover img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform .4s; }
.card:hover .cover img { transform: scale(1.04); }
.cover-fallback { width: 100%; height: 100%; display: grid; place-items: center; background: linear-gradient(135deg, var(--g1), var(--g2)); }
.cover-fallback span { font-size: 52px; font-weight: 800; color: rgba(255,255,255,.9); letter-spacing: -.03em; text-shadow: 0 2px 18px rgba(0,0,0,.35); }
.body { padding: 15px 16px 14px; }
.name { font-size: 15.5px; font-weight: 650; letter-spacing: -.01em; }
.desc { color: #8b93a7; font-size: 13px; line-height: 1.55; margin: 6px 0 12px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; min-height: 40px; }
.meta { display: flex; align-items: center; gap: 12px; font-size: 12px; color: #7a8296; }
.lang { display: inline-flex; align-items: center; gap: 5px; }
.lang i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.stars { margin-left: auto; }
footer { margin-top: 60px; text-align: center; color: #5b6273; font-size: 12.5px; line-height: 1.9; }
footer a { color: #8b7cf6; text-decoration: none; }
'''


def find_preview(name, prev_files):
    exact = [f'{name}.png', f'{name}-card.png', f'{name}-preview.png', f'{name}-prod.png']
    for e in exact:
        for f in prev_files:
            if f.lower() == e.lower():
                return f
    cands = [f for f in prev_files if f.lower().startswith(name.lower() + '-')]
    return sorted(cands)[0] if cands else None


def load_repos(repos_file):
    if repos_file:
        with open(repos_file, encoding='utf-8') as f:
            return json.load(f)
    req = urllib.request.Request(API, headers={'User-Agent': 'neko-wall'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', default='out', help='输出目录')
    ap.add_argument('--repos', help='本地仓库 JSON（离线模式）')
    ap.add_argument('--previews', default=os.path.expanduser('~/work/projects/_previews'),
                    help='封面图目录')
    args = ap.parse_args()

    out = args.out
    os.makedirs(os.path.join(out, 'previews'), exist_ok=True)
    prev_files = os.listdir(args.previews) if os.path.isdir(args.previews) else []

    repos = [r for r in load_repos(args.repos)
             if r['name'] not in PROFILE and not r.get('archived')]
    repos.sort(key=lambda r: r.get('updated_at') or '', reverse=True)

    cards = []
    with_cover = 0
    for i, r in enumerate(repos):
        name = r['name']
        desc = html.escape((r.get('description') or '暂无描述').strip())
        lang = r.get('language') or 'Other'
        color = LANG_COLORS.get(lang, '#8b93a7')
        stars = r.get('stargazers_count', 0)
        date = (r.get('updated_at') or '')[:10]
        pf = find_preview(name, prev_files)
        if pf:
            shutil.copy(os.path.join(args.previews, pf),
                        os.path.join(out, 'previews', pf))
            cover = f'<img src="previews/{pf}" alt="{html.escape(name)}" loading="lazy">'
            with_cover += 1
        else:
            g1, g2 = PALETTES[i % len(PALETTES)]
            initial = html.escape(name[0].upper())
            cover = (f'<div class="cover-fallback" style="--g1:{g1};--g2:{g2}">'
                     f'<span>{initial}</span></div>')
        search_key = html.escape((name + ' ' + (r.get('description') or '')).lower())
        cards.append(f'''<a class="card" href="{r['html_url']}" target="_blank" rel="noopener" data-search="{search_key}">
  <div class="cover">{cover}</div>
  <div class="body">
    <div class="name">{html.escape(name)}</div>
    <p class="desc">{desc}</p>
    <div class="meta">
      <span class="lang"><i style="background:{color}"></i>{lang}</span>
      <span class="stars">★ {stars}</span>
      <span class="date">{date}</span>
    </div>
  </div>
</a>''')

    langs = {r.get('language') for r in repos if r.get('language')}
    latest = repos[0].get('updated_at', '')[:10] if repos else ''

    top = f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>项目墙 · {USER}</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
<header>
  <div class="eyebrow">ᓚᘏᗢ &nbsp;Daily Projects · 项目墙</div>
  <h1>{USER} 的<span>项目宇宙</span></h1>
  <p class="sub">从每日小工具到个人基础设施，一共 {len(repos)} 个项目，持续更新中喵。</p>
  <div class="stats">
    <span class="chip"><b>{len(repos)}</b> 个项目</span>
    <span class="chip"><b>{len(langs)}</b> 种语言</span>
    <span class="chip">最近更新 <b>{latest}</b></span>
  </div>
</header>
<div class="search"><input id="q" type="search" placeholder="搜索项目名或描述…"></div>
<main class="grid" id="grid">
'''
    bottom = f'''
</main>
<footer>
  <div>由阿喵在云端生成 · 数据来自 GitHub API</div>
  <div><a href="https://github.com/{USER}" target="_blank" rel="noopener">github.com/{USER}</a></div>
</footer>
</div>
<script>
const q = document.getElementById('q');
q.addEventListener('input', () => {{
  const v = q.value.trim().toLowerCase();
  document.querySelectorAll('.card').forEach(c => {{
    c.style.display = (c.dataset.search || '').includes(v) ? '' : 'none';
  }});
}});
</script>
</body>
</html>
'''

    with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(top)
        f.write('\n'.join(cards))
        f.write(bottom)

    print(f'生成完成: {len(repos)} 张卡片（{with_cover} 张有封面图）-> {out}/index.html')


if __name__ == '__main__':
    main()
