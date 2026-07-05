# 项目目录

## 核心代码

- `main.py`：Flask Web 服务入口
- `music_api.py`：网易云 API 封装与 Cookie 工具
- `music_downloader.py`：下载与音频封装
- `qr_login.py`：扫码登录模块

## 前端

- `templates/`：Web 页面模板
- `electron/`：Electron 桌面壳

## 运行与脚本

- `scripts/`：统一入口脚本
- `start-web.bat`：本地 Web 一键启动
- `start-electron.bat`：桌面端一键启动
- `build-electron.bat`：Windows 便携包构建
- `start-local.ps1`：本地服务管理
- `stop-local.ps1`：本地服务停止

## 运行态目录

- `runtime/config/`：Cookie、会员备注等配置
- `runtime/logs/`：服务与启动日志
- `runtime/downloads/`：本地下载文件
- `runtime/state/`：PID 与状态文件

## 测试与工具

- `tests/`：单元与回归测试
- `tools/`：自检、网络诊断、质量审计

## 打包产物

- `dist/`：Electron 打包输出
