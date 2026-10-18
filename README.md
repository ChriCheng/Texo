<p align="center" style="margin-bottom: 0">
  <img src="./assets/svg/logo-text.svg#gh-light-mode-only" alt="Texo Logo" width="300"/>
  <img src="./assets/svg/logo-text-dark.svg#gh-dark-mode-only" alt="Texo Logo" width="300"/>
</p>

# Texo：macOS 本地文字与公式识别

本 fork 基于 [alephpi/Texo](https://github.com/alephpi/Texo)，提供可从 Spotlight 或 Finder 打开的 macOS 菜单栏应用。截图、选择图片或读取剪贴板图片，即可识别公式，以及中文／英文与公式混排内容，并复制到 Obsidian 或 PowerPoint。

**普通使用无需训练模型，也无需配置在线 OCR 服务。** 首次安装需要联网下载依赖和模型，之后识别与 PPT 格式转换在本机完成，图片不上传到 OCR 服务。

[上游在线体验](https://texocr.netlify.app) · [技术报告：arXiv](https://arxiv.org/abs/2602.17189) · [HAL](https://hal.science/hal-05510395)

## 当前基本功能

| 功能 | 当前实现 |
| --- | --- |
| 公式识别 | 将单个公式图片转换为可编辑 LaTeX |
| 中文／英文与公式混排 | 按单栏阅读顺序输出正文和公式；正文使用 macOS Vision，公式区域由 Pix2Text MFD 检测，再由 Texo 识别 |
| 多种图片来源 | 选择本地图片、识别剪贴板图片、临时框选截图 |
| 全局截图快捷键 | 默认 `⌘L`，在其他应用前台也能触发；截图和识别期间自动隐藏看板，完成后展示结果 |
| 菜单栏与结果看板 | 点击图标打开菜单；白色看板显示图片预览与可编辑识别结果；`⌘⇧;` 显示／收起看板 |
| 识别进度 | 识别时图标切换为饼状进度，根据已完成阶段／公式区域推进，完成后恢复原图标 |
| 普通复制 | 输出 LaTeX／Markdown，纯公式可选 `LaTeX`、`$LaTeX$`、`$$LaTeX$$`，不额外添加末尾换行 |
| PPT 专用复制 | 将正文和公式转换为适合 PowerPoint 粘贴的富文本，公式以可编辑对象导入 |
| 自动复制与选区复制 | 识别成功后按默认模式自动复制；编辑框的 `⌘C`、右键复制也遵循该模式，并只复制所选内容 |
| 编辑与撤销 | 支持 `⌘A`、`⌘C/X/V`、`⌘Z`、`⌘⇧Z`；修改结果后可继续复制，剪切保持普通文本编辑行为 |
| 快捷键设置 | 可分别修改截图快捷键和看板快捷键，保存后立即生效并记住设置 |
| 登录时自动启动 | 可在菜单中开启；登录后后台常驻，退出应用不会立即自动重启 |

## 安装

### 1. 准备环境

- **Apple Silicon Mac（M 系列芯片），macOS 13 或更新版本**。以下安装流程面向该平台；Intel Mac 需要另行调整依赖，不在当前验证范围内。
- **Python 3.11 或 3.12，包含 Tk 和开发运行库**。打包需要 `Python.h` 和 `libpythonX.Y.dylib`；推荐使用带 Tk 的 Conda／Miniforge 环境。
- **Git、Apple Command Line Tools**，用于获取代码、构建应用和首次编译中文识别工具。
- **Pandoc**：使用 PPT 专用复制时需要；仅复制 LaTeX／Markdown 可不安装。

检查当前 Python 是否包含 Tk：

```sh
python3 --version
python3 -c 'import tkinter; print(tkinter.TkVersion)'
```

如果缺少 `_tkinter`，可在已安装的 Conda／Miniforge 中创建环境，再继续后续步骤：

```sh
conda create -n texo python=3.11 tk
conda activate texo
```

尚未安装 Apple Command Line Tools 时执行，并完成系统安装提示：

```sh
xcode-select --install
```

使用 PPT 专用复制时安装 Pandoc（以下命令需要已安装 Homebrew）：

```sh
brew install pandoc
pandoc --version
```

### 2. 获取代码、安装依赖与模型

最近的 macOS、PPT 复制和编辑器修复目前位于 **`codex/macos-local-ocr`** 分支，以下命令对应本文介绍的功能：

```sh
git clone --branch codex/macos-local-ocr --single-branch https://github.com/ChriCheng/Texo.git
cd Texo
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-macos.txt
.venv/bin/python scripts/python/hf_hub.py pull --mixed
```

公式模型和混排检测模型保存在 `model/`，无需下载训练数据。混排检测器为 [Pix2Text MFD 1.5](https://huggingface.co/breezedeus/pix2text-mfd-1.5)；如果本机已有对应 Pix2Text 缓存，识别时也可复用。

### 3. 创建并打开 Texo.app

在项目目录执行：

```sh
.venv/bin/python scripts/python/build_macos_app.py --output /Applications/Texo.app
open /Applications/Texo.app
```

如果没有 `/Applications` 写入权限，可改为安装到个人应用目录：

```sh
.venv/bin/python scripts/python/build_macos_app.py --output ~/Applications/Texo.app
open ~/Applications/Texo.app
```

之后可按 `⌘Space`，搜索 **Texo** 打开，也可以从 Finder 双击应用。Texo 常驻菜单栏，不显示 Dock 图标。点击菜单栏图标可打开菜单，再选择 **显示／收起结果** 打开看板。

**当前 `.app` 依赖本机项目目录、`.venv`、模型和基础 Python 环境，并非可单独拷贝到其他电脑的完整安装包。** 安装后请保留这些路径；移动项目或更换基础 Python 环境后，需要重新打包。

### 4. 授予截图权限

第一次截图时，在 **系统设置 → 隐私与安全性 → 屏幕录制** 中允许 **Texo**，然后完全退出并重新打开应用。终端的授权不会自动继承给 Texo.app。

当前应用使用本地临时签名；重新构建原生组件后，macOS 可能要求重新授权。如果开关已开启但仍无法截图，先退出 Texo，关闭并重新开启该开关，再打开应用。仍无效时，可退出应用后仅重置 Texo 的授权记录，再打开并授权：

```sh
tccutil reset ScreenCapture com.chricheng.texo
```

首次识别还会加载模型、编译并缓存中文识别工具，通常比后续识别慢。

## 基本使用

### 截图、图片文件与剪贴板图片

1. 在菜单中选择 **中文与公式** 或 **公式** 模式。
2. 按 `⌘L` 并框选内容，或选择 **选择图片**／**识别剪贴板**。
3. 等待菜单栏进度结束；看板自动展示图片和识别结果，并按默认复制方式写入剪贴板。
4. 直接在目标应用中按 `⌘V` 粘贴；需要修改时，先编辑看板中的结果，再复制。

按 `Esc` 可取消截图。临时截图加载后会删除；取消或识别失败保留原剪贴板。菜单中的 **识别剪贴板** 需要实际图片数据，复制一个图片文件路径不能代替图片。也可以先用 macOS 的 `⌃⌘⇧4` 将框选截图存入剪贴板，再识别。

### 选择复制方式

菜单中的 **普通复制** 和 **PPT 专用复制** 是互斥的默认选项；默认是普通复制，修改后会记住。自动复制、菜单的 **复制结果**、编辑框的 `⌘C` 和右键复制都遵循该选择。

| 用途 | 选择与操作 |
| --- | --- |
| Obsidian、Markdown 或 LaTeX 编辑器 | 选择 **普通复制**；纯公式可选三种公式格式，默认 `$$LaTeX$$` |
| PowerPoint | 选择 **PPT 专用复制**；识别完成后直接在 PPT 中按 `⌘V`，或编辑结果后重新复制 |
| 临时复制整段源码 | 点击看板的 **复制公式**，不受默认复制方式影响 |
| 临时复制整段 PPT 内容 | 点击看板的 **复制到 PPT**，不受默认复制方式影响 |
| 只复制部分内容 | 在结果编辑框中选择文字，再按 `⌘C`；使用当前默认复制方式 |

**看板显示可编辑的 LaTeX／Markdown 源码；PPT 剪贴板保存转换后的公式富文本。** PPT 不会自动渲染普通文本中的美元符号公式，因此需要选择 PPT 专用复制，而不是把普通源码直接贴入 PPT。

混排结果保留正文，行内公式使用 `$...$`，独立公式使用 `$$...$$`，不会给整段正文再套一层公式标记。纯公式格式设置仅适用于单个公式；混排结果中的格式选择器会禁用。

两枚固定复制按钮始终复制当前编辑后的完整结果；`⌘C` 只复制选区。剪切 `⌘X` 保持同步普通文本复制与删除，支持撤销。新的识别结果会开始新的撤销历史。

PPT 转换需要 Pandoc，支持的命令也取决于 PowerPoint 的 MathML 导入能力。转换失败会显示错误并保留原剪贴板。识别后仍应检查文字和公式。

### 快捷键与后台运行

| 操作 | 默认快捷键／入口 |
| --- | --- |
| 全局框选截图识别 | `⌘L` |
| 显示／收起结果看板 | `⌘⇧;` |
| 隐藏看板 | `Esc` 或点击看板外部 |
| 修改快捷键 | 图标菜单 → **快捷键设置…** → 录制组合键 → **应用** |
| 登录后自动启动 | 图标菜单 → 勾选 **登录时自动启动** |
| 完全退出 | 图标菜单 → **退出 Texo**，或 Texo 活跃时按 `⌘Q` |

全局快捷键只在 Texo 运行时生效，可能与其他应用冲突；可在设置中重新绑定。两组快捷键必须不同，包含 Command、Control 或 Option，并避开保留的常用编辑快捷键。被其他程序占用时会提示错误，不保存无效设置。

登录启动默认需要用户自行开启。隐藏看板不会退出应用；完全退出会释放快捷键，下一次登录是否启动仍取决于保存的开关设置。

## 命令行与更新

只识别文件、不打开应用：

```sh
# 单个公式：输出 LaTeX
.venv/bin/python main.py path/to/formula.png

# 正文与公式混排：输出 Markdown
.venv/bin/python main.py --mode mixed path/to/chinese-and-math.png
```

`./launch_macos.command` 或双击该文件可打开备用的终端桌面窗口；该窗口不提供原生菜单栏常驻和登录启动功能。日常使用建议打开已安装的 **Texo.app**。

更新前先从菜单退出 Texo，再在此功能分支的项目目录中执行：

```sh
git pull --ff-only
.venv/bin/python -m pip install -r requirements-macos.txt
```

仅更新 Python 后端时，重新打开应用即可；更新了 `scripts/macos/` 下的原生组件或更换运行环境路径时，需要重新执行打包命令，并按系统提示刷新录屏权限。不要在旧应用仍运行时替换源码和原生组件。

本 fork 的个人稳定分支为 `main`，新功能在功能分支上开发；是否合并上游更新由维护者手动决定，不自动同步或推送到 `alephpi/Texo`。

## 当前范围与排查

- 当前混排识别面向单栏截图；多栏、复杂表格和手写内容尚未充分验证。
- 小字体、模糊截图、特殊字形、复杂公式、行号和标点可能识别错误；裁切应包含完整公式，程序不会补出截图外的内容。
- PPT 复制传递正文与可编辑公式，不复原原文档主题、字体或幻灯片布局。
- 普通使用不需要 GPU 或训练环境；桌面应用目前仅面向 macOS。
- 启动失败可检查项目内 `.local/texo-app.log`；缺少 `_tkinter`、Python 开发运行库、模型或 Pandoc 时，应先补齐对应依赖。

开发者可运行已有检查；部分原生测试需要在正常 macOS 会话中执行：

```sh
.venv/bin/python -m unittest discover -s tests -v

# 可选：真实 macOS 桌面／OCR 集成测试；先退出正在运行的 Texo
TEXO_TEST_GUI=1 .venv/bin/python -m unittest discover -s tests -v
```

## 上游模型与训练

以下保留上游项目的模型介绍、评测数据和训练说明；这些数据不是本 fork 的桌面功能测试结果。只使用 macOS 应用时，无需配置训练环境。

<details>
<summary>展开上游模型背景、性能与训练方法</summary>

### Features
- Free and open-source.
- Fast and lightweight inference.
- Trainable on consumer's-level GPU.
- Well organized code as a tutorial.
- [Running in browser!](https://github.com/alephpi/Texo-web)

### Prelude
Despite a growing number of STEM and AI learners with their note-taking needs today, a free, fast, more accessible yet precise LaTeX OCR tool is still absent. Lying exactly in the comfort zone of machine learning due to the closed vocabulary and less generalization requirements, such classical pattern recognition task can be considered as solved thanks to recent deep learning progress(TrOCR, GOT-2.0, UniMERNet, PPFormulaNet). So here comes the Texo, which tackles this problem in the scope of a personal project.

It is also a comprehensive practice to combine the knowledge and experiences I learned so far from school and online, as well as a tentative contribution to my beloved open source community.

### Performance

Texo is a distilled version of PPFormulaNet-S and finetuned on UniMERNet-1M, hence it should preserve the most part of the performance compared to PPFormulaNet-S. Here is the evaluation results on the UniMERNet-Test dataset.

|               Model               |      Params      | Metric        | SPE    | CPE    | SCE    | HWE    |
| :-------------------------------: | :--------------: | ------------- | ------ | ------ | ------ | ------ |
|  UniMERNet-T<sup>&dagger;</sup>   |       107M       | BLEU          | 0.909  | 0.902  | 0.566  | 0.883  |
|                                   |                  | Edit distance | 0.066  | 0.075  | 0.239  | 0.078  |
| PPFormulaNet-S<sup>&dagger;</sup> |       57M        | BLEU          | 0.8694 | 0.8071 | -      | -      |
|                                   |                  | Edit distance | -      | -      | -      | -      |
|     Texo-distill<sup>*</sup>      |       20M        | BLEU          | 0.9014 | 0.8909 | 0.7034 | 0.8606 |
|                                   |                  | Edit distance | 0.0780 | 0.1042 | 0.1941 | 0.0995 |
|     Texo-transfer<sup>*</sup>     | 20M<sup>**</sup> | BLEU          | 0.8597 | 0.8334 | 0.5549 | 0.7973 |
|                                   |                  | Edit distance | 0.0980 | 0.1306 | 0.2187 | 0.0999 |
|     Texo-transfer-onnx            |     as above     | BLEU          | 0.8395 | 0.8136 | 0.5153 | 0.7787 |
|                                   |                  | Edit distance | 0.0980 | 0.1288 | 0.2050 | 0.0976 |

We only list the lightweight version for the SOTA models, as we can see in terms of sequential metrics like BLEU or Edit distance, our model has comparable performance while reducing a lot of parameters. 

> `-` means not reported in the paper.
> 
> &dagger;: Copy from the paper
> 
> *: Texo-distill uses the same tokenizer as UniMERNet and PPFormulaNet, hence the sequential metrics are strictly comparable. While Texo-transfer uses a customized tokenizer hence the metrics are not comparable (we have a shorter sequence length, see more in [notes](./TechnoSelection/notes.md)).
> 
> **: Slightly less than Texo-distill as the tokenizer's vocab is smaller.

 <img width="2035" height="480" alt="image" src="https://github.com/user-attachments/assets/273e115a-4bbf-4a0f-a3d5-54746c417fa7" />

### Full training environment

```sh
git clone https://github.com/alephpi/Texo
uv sync
```
> For those who don't use uv, it worths to try it. For those who insist not to use, I guess you know how to adapt.

### Download model
```sh
# model only
python scripts/python/hf_hub.py pull
```
```sh
# for those who want to train from useful checkpoints
python scripts/python/hf_hub.py pull --with_useful_ckpts
```

### Inference
Check [`demo.ipynb`](./demo.ipynb)

### Training

#### Requirements
- Mine: 50G CPU memory, A40/L40S 46G.
- Recommend: 50G CPU memory, 40G GPU memory.
- Minimal: 20G CPU memory(with streaming dataloading) and 16G GPU memory(with accumulative gradient).

#### Download dataset (UniMER-1M)
Following https://huggingface.co/datasets/wanderkid/UniMER_Dataset as what I've done

If you are lazy, use the one that I arranged and normalized.
- https://huggingface.co/datasets/alephpi/UniMER-Train
- https://huggingface.co/datasets/alephpi/UniMER-Test

If you are interested in all the preprocessings, check [here](./data/tokenizer) and [here](./scripts/python/normalize.py), where I collected and sorted all the useful KaTeX commands.

#### Launch
We use `hydra` to manage training configurations and experiments.

```sh
# train
python src/train.py
```
```sh
# resume from a checkpoint
python src/train.py training.resume_from_ckpt="<ckpt_path>"
```
```sh
# debug
python src/train.py --config-dir="./config" --config-name="train_debug.yaml"
```
```sh
# train on a slurm cluster
python src/train.py --multirun --config-dir="./config" --config-name="train_slurm.yaml"
```
See other training configurations in [config](./config/) directory.

#### Log
The training results are stored in [outputs](./outputs) directiory. To visualize it, run

```sh
tensorboard --logdir outputs
```

#### Figures
Some beautiful loss curves to give you an impression of the loss scale and the convergence process.

##### Training loss
<img src="./assets/train_loss.png">

##### Validation loss
<img src="./assets/val_loss.png">

##### BLEU
<img src="./assets/BLEU.png">

##### Edit distance
<img src="./assets/edit_distance.png">

##### Learning rate
<img src="./assets/learning_rate.png">

### Reproduce the whole work

If you want to start from scratch, check my [notes](./TechnoSelection/notes.md)

</details>

## Acknowledgements

- [transformers](https://github.com/huggingface/transformers): framework, model decoder, tokenizer
- [UniMERNet](https://github.com/opendatalab/UniMERNet): dataset, image processor
- [Im2Markup](https://github.com/harvardnlp/im2markup): latex preprocessing
- [KaTeX](https://github.com/KaTeX/KaTeX): latex vocabulary for training tokenizer and latex parser for preprocessing
- [my-unimernet](https://github.com/ParaN3xus/my-unimernet/blob/main/unimernet/components/processor/image_processor.py): image processor (plus a nice codebase to demystify UniMERNet)
- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR/blob/main/ppocr/modeling/backbones/rec_pphgnetv2.py): model architecture, pretraining weights
- [PaddleOCR2Pytorch](https://github.com/frotms/PaddleOCR2Pytorch) and [D-FINE](https://github.com/Peterande/D-FINE): model encoder implementation
- [Im2Markup](https://github.com/harvardnlp/im2markup), [LaTeX-OCR](https://github.com/lukas-blecher/LaTeX-OCR) and [TrOCR](https://github.com/microsoft/unilm/tree/master/trocr): pioneers
- [MixTeX](https://github.com/RQLuo/MixTeX-Latex-OCR) and [TexTeller](https://github.com/OleehyO/TexTeller): motivation
- Telecom Paris for providing the GPU cluster.

>[!Note]
> Feel honored been collected in [@ruanyf's weekly](https://www.ruanyifeng.com/blog/2025/11/weekly-issue-372.html), if you are a user from there, and have an issue on visit the website, please leave a message in [Texo-web](https://github.com/alephpi/Texo-web) repo. Due to my limited front-end skills, please contribute to help me in any form.
> 
> 很荣幸被 [《阮一峰的科技周刊》](https://www.ruanyifeng.com/blog/2025/11/weekly-issue-372.html) 收录，如果你从那里过来，并且在访问 demo 网站时出现 bug，请移步至 [Texo-web](https://github.com/alephpi/Texo-web) 仓库报告。由于我前端水平有限，欢迎各位不吝赐教。

感谢<a href="https://linux.do" alt="LINUX DO"><img src="https://shorturl.at/ggSqS" /></a>的宣传

## License
[AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html)

Copyright (C) 2025-present Sicheng Mao <maosicheng98@gmail.com>

## Authorization
A limited, non-transferable LGPL-2.1 license is specially granted to Charlie for sole use within the macOS app [Texo OCR](https://github.com/zclk9000/texoocr) only.
All other usages are subject to AGPL-3.0 by default.

## Star History

[![Star History Chart](https://star-history.dera.page/svg?repos=alephpi/Texo&type=date&legend=top-left)](https://star-history.dera.page/#alephpi/Texo&type=date&legend=top-left)
