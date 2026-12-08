# neko-wall

**AAAAyano206 的项目墙**：把 GitHub 上的仓库聚合成一个静态页面，深色卡片、封面图、搜索过滤。

线上：<http://139.224.247.100/>

## 生成

```bash
python3 gen.py --out build
```

默认从 GitHub API 拉仓库列表；封面图自动从 `~/work/projects/_previews/` 匹配（`<repo>.png`、`<repo>-card.png`、`<repo>-preview.png`、`<repo>-prod.png`，兜底 `<repo>-*.png`）。没有封面的仓库用渐变色 + 首字母占位。

离线模式（用本地 JSON）：

```bash
python3 gen.py --repos repos.json --out build
```

## 部署

```bash
bash deploy.sh
```

rsync 到阿里云 ECS 的 `/var/www/neko-projects`，nginx 以 `default_server` 提供静态服务。

## 自动更新

项目墙每天 **09:00（北京时间）** 在阿里云 ECS 上自动重建，本机无需开机：

- 脚本部署在 ECS 的 `/opt/neko-wall/`
- crontab：`0 9 * * * cd /opt/neko-wall && /usr/bin/python3 gen.py --out /var/www/neko-projects --previews _previews >> /var/log/neko-wall.log 2>&1`
- 新增封面图后，从本机同步过去：`rsync -az ~/work/projects/_previews/ root@139.224.247.100:/opt/neko-wall/_previews/`

## 每日巡检

`patrol.py` 每天 **08:30** 在 ECS 上跑，生成 <http://139.224.247.100/reports/>：

- 每个仓库的最新 CI 结论
- 最后更新时间、≥30 天未动的仓库
- 异常优先排序（CI 失败 > 久未更新）

需要 ECS 的 `/opt/neko-wall/pat` 放一个**只读** fine-grained token（Actions / Metadata Read-only），脚本从文件读取，不落日志。

## 目录

| 文件 | 说明 |
|---|---|
| `gen.py` | 拉数据 + 生成 `index.html` |
| `deploy.sh` | 生成并 rsync 到 ECS |
| `screenshot.png` | 页面预览 |
