# AutoFlow AI - Natural Language Automation Platform

AutoFlow AI 是一个基于自然语言驱动的下一代自动化测试平台。它允许测试人员使用简单的英语（或自然语言）编写测试用例，并由 AI 智能解析为可执行的 Playwright 脚本。

## 🌟 核心特性

*   **No-Code**: 像写文档一样写测试。
*   **AI 驱动定位**: 不再需要维护脆弱的 XPath/CSS Selector，系统根据语义自动寻找元素。
*   **复杂交互支持**: 自动处理下拉框、拖拽、滑块、Shadow DOM 等复杂场景。
*   **自愈能力**: 页面结构微调不影响脚本执行。

## 🛠️ 环境准备 (Prerequisites)

在运行本项目之前，请确保已安装以下依赖：

### 1. Python 环境
建议使用 Python 3.8+。

```bash
# 创建虚拟环境 (可选)
python -m venv venv
# Windows 激活
.\venv\Scripts\activate
# Mac/Linux 激活
source venv/bin/activate
```

### 2. 安装依赖包

```bash
pip install playwright
```

### 3. 安装浏览器驱动
Playwright 需要下载配套的浏览器二进制文件。

```bash
playwright install chromium
```

## 🚀 快速开始 (Quick Start)

### 1. 编写测试脚本
在 `AutoFlowAI/testcase_repo` 目录下创建一个 `.apa` 文件（例如 `my_test.apa`）：

```text
# my_test.apa
open "https://www.google.com"
type in "Playwright Python" in search input box
click_text "Google Search"
```

### 2. 运行测试

**方式 A：自动扫描并运行**
如果不带参数，系统会自动运行 `testcase_repo` 中的第一个脚本。

```bash
python AutoFlowAI/main.py
```

**方式 B：指定脚本运行**

```bash
python AutoFlowAI/main.py AutoFlowAI/testcase_repo/rakuten_login.apa
```

## 📂 项目结构

```
AutoFlowAI/
├── core/               # 核心逻辑
│   └── orchestrator.py # 测试编排引擎
├── runner/             # 执行层
│   └── playwright_driver.py # Playwright 封装与智能定位
├── reporter/           # 报告层
│   └── simple_reporter.py   # 测试报告生成
├── testcase_repo/      # 测试用例仓库 (*.apa)
├── main.py             # CLI 入口
└── interaction_engine.py # 复杂交互 POC (拖拽/滑块等)
```

## 📝 脚本语法指南

*   `open "url"`: 打开网页
*   `click_text "text"`: 点击包含指定文本的元素
*   `type in value in description`: 在描述对应的输入框中输入内容
*   `save "value" as key`: (规划中) 保存变量
