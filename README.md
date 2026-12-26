# 课程随身练 · Android 移动版 (Course Pocket Android)

<p align="center">
  <img src="android/res/drawable-nodpi/app_icon.png" width="96" height="96" alt="课程随身练图标" />
</p>

<p align="center">
  <strong>基于原生 Android WebView + JNI 本地大模型 (llama.cpp) + 离线 PP-OCRv5 + 强化学习分题模型的移动端医学题库学习与智能导题应用</strong>
</p>

<p align="center">
  <img alt="Version" src="https://img.shields.io/badge/version-3.1.0%20(build%2057)-blue.svg" />
  <img alt="Android" src="https://img.shields.io/badge/Android-7.0%2B%20(API%2024--35)-3DDC84.svg" />
  <img alt="ABI" src="https://img.shields.io/badge/ABI-arm64--v8a%20%7C%20x86__64%20%7C%20armeabi--v7a%20%7C%20x86-0078D6.svg" />
  <img alt="OCR" src="https://img.shields.io/badge/OCR-PP--OCRv5%20Mobile-brightgreen.svg" />
  <img alt="License" src="https://img.shields.io/badge/license-MIT-green.svg" />
</p>

---

## 核心特性

- **原生 Android 轻量容器与零依赖工具链构建**
  - 纯原生 Java（15 个核心类）+ `AndroidManifest.xml`（`minSdk 24 / targetSdk 35`），无需笨重 Gradle 工程即可通过 `aapt2 + javac + d8 + zipalign + apksigner` 构建并输出 v2/v3 签名 APK。
  - 独立双 WebView 架构（学习主视图 + 懒加载导入视图 `ImportService` 前台保活），切回后台或切换题目时导入任务、Worker 与文件句柄不中断。
  - 严格的本地虚拟域隔离（`https://appassets.androidplatform.net/`），禁用 `file://` 与混合内容加载，防路径穿越。
- **离线高精度 OCR（PP-OCRv5）与强化学习智能分题**
  - 内置 `ONNX Runtime Web (WASM SIMD)` + **PP-OCRv5 Mobile 检测/识别权重** + 医学词典纠错（`medical.json`），完全离线识别扫描 PDF 与手机拍照试卷。
  - 自研轻量化神经边界分题模型 `boundaries.bin`（61 维上下文特征）与选项权重 `label_weights.js`，支持单选、多选、判断、多空填空、简答、名词解释与论述题结构化解析。
  - 原生支持导入 Word（`.doc/.docx`）、PDF（文字型与扫描版）、图片、剪贴板粘贴、网页链接与 `course-bank-1` JSON 题库。
- **端侧 JNI 大模型校对与多模态直读（Qwen + llama.cpp）**
  - 通过 `native/qwen/bridge.cpp` 封装 `llama.cpp`（支持 `arm64-v8a` OpenCL GPU / CPU 及 `x86_64`），在用户主动授权后按需下载 `Qwen3.5-2B / 4B Q4_K_M`（GGUF）及 `mmproj` 视觉投影器，所有权重按 SHA-256 校验并保存在应用专属 `noBackupFilesDir`。
  - 同时支持可选接入云端多模态 API（DeepSeek / 兼容 OpenAI 接口）进行疑难复核。
- **内置 OTA 差分更新与跨端进度同步**
  - `AppUpdates.java` + `ApkDelta.java`（自研 `CRD1` 压缩成员级差分补丁格式）支持在线检查 `latest.json`、校验 APK 签名证书与 SHA-256，大幅节省更新流量。
  - `PocketSync.java` + `sync.js` 支持与 Windows 桌面版跨设备增量同步题库、媒体图片、错题本、收藏与做题进度。

---

## 系统架构概览

```text
Android 原生壳 (org.codex.course.review · Java 8 / API 24–35)
  ├── StudyActivity / ImportService       双 WebView 调度 + 前台保活 + 主题/状态栏适配
  ├── BankTransfer / BankProvider         文档/图片/网页/JSON 读写与安全文件分享
  ├── OfflineAI  ──▶ JNI (libcourse_qwen.so / libcourse_opencl.so · llama.cpp)
  ├── CloudImport / DeepSeekImport        可选云端多模态识图与解析
  ├── PocketWindow / PocketSync           跨端题库与刷题进度增量同步
  └── AppUpdates / ApkDelta / CoursePacks 在线 OTA 差分更新 + 学科资源包哈希缓存
        │
        ▼  (虚拟本地安全域 appassets.androidplatform.net)
移动端 WebView 前端与离线识别引擎 (web/)
  ├── 首页 / 复习清单 / 题库刷题 / 错题集 / 遮义自测 / 设置与字号调节
  └── import/ (PP-OCRv5 WASM + boundaries.bin 分题模型 + PDF.js / JSZip)
```

---

## 目录结构

```text
.
├── android/
│   ├── AndroidManifest.xml                  # 清单（package / 权限 / Provider / Service / Activity）
│   ├── res/drawable-nodpi/app_icon.png      # 应用图标
│   └── src/org/codex/course/review/         # 15 个 Android 原生 Java 源码
│       ├── StudyActivity.java               # 主 Activity（双 WebView、安全域拦截、主题与缓存）
│       ├── AppUpdates.java / ApkDelta.java  # 在线检查更新、签名校验与 CRD1 差分补丁还原
│       ├── UpdateProvider.java / UpdateTransfer.java
│       ├── BankTransfer.java / BankProvider.java / LegacyImport.java
│       ├── CoursePacks.java                 # 外置学科包哈希索引与按需加载
│       ├── OfflineAI.java                   # JNI 本地 Qwen GGUF 模型管理与校验
│       ├── CloudImport.java / DeepSeekImport.java
│       ├── PocketWindow.java / PocketSync.java
│       └── ImportService.java               # 导入任务前台保活服务与通知进度
├── native/qwen/                             # Android NDK JNI 桥接源码与 CMake 构建脚本
│   ├── CMakeLists.txt / bridge.cpp / unsupported.cpp / build.ps1 / README.md
│   └── prebuilt/                            # 预编译 4 ABI 原生库（arm64-v8a / x86_64 / armeabi-v7a / x86）
├── web/                                     # 移动端界面、刷题脚本、云同步与离线 OCR 导题引擎
│   ├── landing.html / updates.html / updates.js
│   ├── courses.css / course-switch.js / practice-hooks.js / preferences.js
│   ├── progress.js / packs.js / reader.js / reader.css / swipe.js / sync.js / sync.css
│   ├── medpsych-scope.js / medenglish.css / medenglish_mobile.js
│   ├── cloud-sync/progress-sync.sql         # 进度同步数据库迁移 SQL
│   └── import/                              # PP-OCRv5 ONNX + WASM + RL 分题模型 + PDF/Word 解析
├── scripts/
│   ├── build_apk.py                         # Android APK 编译、打包、对齐与 v2/v3 签名脚本
│   ├── prepare_release.py                   # 生成 latest.json 与 CRD1 增量更新补丁
│   ├── genetics*.py / medenglish.py         # 学科复习讲义与医学英语移动端打包器
│   └── tests/                               # 端到端与模块回归验证脚本（verify_*.cjs / *.py）
└── .github/                                 # CI 自动语法检查、Issue/PR 模板与 Release 自动分类
```

---

## 快速开始（本地构建 APK）

### 环境要求

- **Python** `>= 3.10`
- **JDK** `17+`（编译目标 `--release 8`）
- **Android SDK**（含 `build-tools` 中的 `aapt2`、`d8.jar`、`zipalign`、`apksigner.jar` 以及 `platforms/android-35/android.jar`）
- **Node.js** `>= 20.x`（仅运行 JS 语法检查与回归测试时需要）

### 1. 配置环境变量

**方式 A：使用标准 Android SDK + JDK**
```powershell
$env:ANDROID_SDK_ROOT = "C:\Android\Sdk"
$env:JAVA_HOME        = "C:\Program Files\Eclipse Adoptium\jdk-17"
```

**方式 B：使用整合目录（含 `jdk-*`、`tools`、`platform`）**
```powershell
$env:COURSE_REVIEW_TOOLCHAIN = "你的工具链路径"
```

### 2. 一键构建并签名 APK

```powershell
python scripts/build_apk.py
```

默认输出至 `dist/course-pocket-android.apk`。未指定正式签名时，会在本地 `dist/.signing/` 自动生成开发测试密钥（已加入 `.gitignore`，不会被提交）。

**使用自有正式发布签名（推荐发布时使用）：**
```powershell
$env:COURSE_REVIEW_KEYSTORE     = "D:\secrets\course-review.p12"
$env:COURSE_REVIEW_KEY_ALIAS    = "course-review"
$env:COURSE_REVIEW_APK_PASSWORD = "你的签名密码"
python scripts/build_apk.py -o dist/course-pocket-3.1.0.apk
```

### 3. 下载完整apk软件

详见 https://github.com/looyeii/study

### 4. （可选）重新编译 JNI 原生库 (`libcourse_qwen.so`)

预编译库已存放在 `native/qwen/prebuilt/` 中，常规修改 Java/Web 代码无需重编 C++。如需升级 `llama.cpp` 或修改 `bridge.cpp`，请参见 [native/qwen/README.md](native/qwen/README.md)。

---

## 隐私与免责声明

- **离线优先**：未主动启用云端识图、云端同步或在线检查更新时，所有导入文档、图片、OCR 识别结果与刷题记录均仅保存在设备本地，不会上传至第三方服务器。
- **不包含商业/版权题库**：本开源仓库仅包含应用壳、界面代码、开源识别引擎与通用打包脚本，不含任何受版权保护的商业或机密试题原件。请仅导入并处理您拥有合法使用权的学习资料。

---

## 开源协议与致谢

- 本项目源代码采用 [MIT License](LICENSE) 开源。
- 离线识别与端侧推理能力基于 [PaddleOCR (PP-OCRv5)](https://github.com/PaddlePaddle/PaddleOCR)、[ONNX Runtime](https://github.com/microsoft/onnxruntime)、[llama.cpp](https://github.com/ggml-org/llama.cpp)、[PDF.js](https://mozilla.github.io/pdf.js/) 与 [JSZip](https://stuk.github.io/jszip/)，相关第三方组件遵循各自开源协议（详见 `web/import/` 下对应 LICENSE 文件）。
