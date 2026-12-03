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

## 部署到 Render（免费）

1. 将本仓库推送到 GitHub
2. 注册并登录 [Render](https://render.com)
3. 在 Render 控制台选择 **New → Blueprint**
4. 连接 GitHub 并选择本仓库
5. Render 会自动读取根目录的 `render.yaml`，创建免费 Web Service
6. 部署完成后获得 `https://<app-name>.onrender.com` 公开地址

`render.yaml` 已配置：

```text
运行时：Python 3.12.7
构建命令：python --version
启动命令：python server.py
监听地址：0.0.0.0
端口：使用 Render 提供的 PORT 环境变量
健康检查：/api/health
免费实例：空闲 15 分钟后休眠，下次访问自动唤醒
```

> 免费实例不适合生产环境。网站会实时抓取第三方评分平台，部署后请实际验证搜索与图片代理功能。

## 许可

仅供个人学习与使用。
