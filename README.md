# 跨境中文教学 AI 原型

这是《语料库建设与大模型应用》课程设计方案配套的本地原型，包含两个功能：

- 商品标题优化
- 物流 / 售后客服回复

## 本地运行

在本文件所在的 `outputs` 文件夹中打开终端，运行：

```bash
python3 prototype_app.py
```

然后打开浏览器访问：

```text
http://127.0.0.1:8765
```

## Render 部署

将本文件夹中的以下文件上传到 GitHub 仓库：

```text
prototype_app.py
prototype_knowledge_base_reviewed.jsonl
README.md
```

建议把这三个文件直接放在 GitHub 仓库的根目录，不要再套一层 `outputs` 文件夹。

在 Render 创建 Web Service 时填写：

```text
Runtime: Python 3
Build Command: echo "No dependencies"
Start Command: python3 prototype_app.py
```

如果 GitHub 仓库中保留了 `outputs` 文件夹，则将启动命令改为：

```text
Start Command: python3 outputs/prototype_app.py
```

程序在本地运行时监听 `127.0.0.1:8765`；部署到 Render 后会自动读取平台提供的 `PORT` 环境变量，并监听 `0.0.0.0`。

## 说明

当前原型使用本地规则、模板和 JSONL 语料库完成检索与生成，不依赖外部 Python 第三方库。正式系统可在此基础上接入向量检索和大语言模型接口。
