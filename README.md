# CineIndex · 电影评分汇总

一次搜索，对比豆瓣、IMDb、Letterboxd、Metacritic 与烂番茄评分。

纯 Python 标准库实现（无第三方依赖），单文件即可运行。

## 功能

- 电影搜索：聚合五大平台的评分与基本信息
- 评分对比：豆瓣 / IMDb / Letterboxd / Metacritic / 烂番茄
- 图片代理：豆瓣海报等图片经服务端代理，避免跨域与防盗链
- 内置 30 分钟缓存与推荐片单

## 本地运行

```bash
python server.py
# 打开 http://127.0.0.1:8765/
```

环境变量：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `CINEINDEX_HOST` | `127.0.0.1` | 监听地址 |
| `PORT` | `8765` | 监听端口 |

## 部署到 Koyeb（免费）

1. 将本仓库推送到 GitHub
2. 注册并登录 [Koyeb](https://www.koyeb.com)
3. *Create Web Service* → 选择本 GitHub 仓库
4. 构建系统自动读取 `railpack.json`（监听 `0.0.0.0:8000`），实例类型选 **Free**
5. 部署完成后获得 `https://<app-name>-<org>.koyeb.app` 公开地址

> 免费实例空闲时会休眠，首次访问约需 10~30 秒唤醒，之后正常。

## 许可

仅供个人学习与使用。
