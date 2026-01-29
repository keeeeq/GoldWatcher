# GoldWatcher Pro 部署指南

本指南提供两种部署方案：
1. **Streamlit Community Cloud (推荐)**：免费、无需运维、即刻上线。
2. **私有 Linux 服务器**：完全控制，适合已有 Miniconda 环境。

---

## 方案一：Streamlit Community Cloud (推荐)

这是最简单的上线方式，你的应用将由 Streamlit 官方免费托管。

### 1. 准备代码库
确保你的代码已经推送到 GitHub。
- 根目录必须包含 `app.py` 和 `requirements.txt`。
- 如果你的代码还在本地，请先上传到 GitHub。

### 2. 连接 Streamlit Cloud
1. 访问 [share.streamlit.io](https://share.streamlit.io/) 并使用 GitHub 账号登录。
2. 点击右上角的 **"New app"**。
3. 选择你的 GitHub 仓库 (`GoldWatcher`)，分支 (`main`)，以及入口文件 (`app.py`)。

### 3. 配置密钥 (Secrets)
应用需要 API Key 才能运行。**千万不要**把 key 直接写在代码里上传到 GitHub。

1. 在部署界面的 "Advanced settings" 中，或者部署后的 App 页面的 Settings -> Secrets 中。
2. 粘贴以下内容（替换为真实 Key）：

```toml
# .streamlit/secrets.toml format

DASHSCOPE_API_KEY = "sk-..."
# 或者 OPENAI_API_KEY = "sk-..."

REFRESH_INTERVAL = 60
USE_MOCK_LLM = "false"
```

### 4. 点击 Deploy 🚀
等待几分钟构建环境，你的应用就会上线了！你会获得一个 `https://goldwatcher.streamlit.app` 这样的永久链接。

---

## 方案二：私有 Linux 服务器 (Miniconda)

既然你的服务器已有 Miniconda，这是最轻量的部署方式。

### 1. 上传代码
将代码上传到服务器（例如 `/root/goldwatcher`）。

### 2. 创建环境
```bash
# 进入目录
cd /root/goldwatcher

# 创建并激活环境
conda create -n gold python=3.10 -y
conda activate gold

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置环境变量
创建一个启动脚本 `run.sh`：
```bash
#!/bin/bash
export DASHSCOPE_API_KEY="sk-你的key"
export USE_MOCK_LLM="false"

# 启动 Streamlit (指定端口 8501)
/root/miniconda3/envs/gold/bin/streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```
*注意：请根据你的 miniconda 安装路径调整 python 路径。*

### 4. 后台运行 (Systemd)
为了保证断开 SSH 后从应用依然运行，建议配置 Systemd 服务。

创建文件 `/etc/systemd/system/goldwatcher.service`：

```ini
[Unit]
Description=GoldWatcher Service
After=network.target

[Service]
User=root
WorkingDirectory=/root/goldwatcher
ExecStart=/bin/bash /root/goldwatcher/run.sh
Restart=always

[Install]
WantedBy=multi-user.target
```

启动服务：
```bash
chmod +x run.sh
systemctl daemon-reload
systemctl start goldwatcher
systemctl enable goldwatcher
```

### 5. 访问
打开浏览器访问 `http://<服务器IP>:8501`。
