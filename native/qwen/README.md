# 组合版离线 OCR 校对

标准模式始终使用内置 PaddleOCR。安卓 64 位应用通过 OfflineAI.java 在应用专属的 noBackupFilesDir 存储模型，用户选择下载后才联网。文件长度与 SHA-256 见该类。GGUF 文字校对只需要基础权重。直接读图还需匹配同一仓库的 mmproj-F16.gguf，按模型分开校验和管理。校对过程不启用服务器。32 位兼容库用于让原有设备继续安装、使用标准模式，不能下载大模型。

## 构建

- Android NDK r28c，Windows 包 SHA1 086bba43ff2f5eb0e387b15c8278bb4e0d89ba1d。CMake 3.31.6，Ninja 1.13.2。
- llama.cpp 取自 PyPI llama_cpp_python-0.3.38.tar.gz 的 vendor/llama.cpp。源包 SHA-256 为 0570c9736b5e2a239b651da18687238eeba7fc2369dcdfd8cbb009dc1321e23f。
- 在本目录运行 build.ps1 -Ndk <NDK目录> -Tools <pip安装cmake和ninja的目标目录> -Llama <vendor/llama.cpp目录> -Build <纯英文临时路径>，之后按常规运行上一级 build_apk.py。已保留编译后的四个 ABI 库，无需每次打包都重新编译。
- 权重为 Unsloth 的 Qwen3.5-2B-Q4_K_M.gguf 和 Qwen3.5-4B-Q4_K_M.gguf，按需下载。Android 端对 2B 和 4B 分别校验。保持原始文件名和哈希一致。

## 复测

沿用 ../ocr_checks 中记录的同批样本。文字校对复测以 llama.cpp b8806 本机服务载入相同的 GGUF，不启用视觉投影，单并发，1536 上下文，256 批大小，128 微批。依次执行 node enhanced.cjs <样本目录> <解出的assets目录> <本机端口> <2或4>。对照 2.4.0 复测报告的说明。测试的本机服务只用于电脑评测，APK 直接调用 JNI。
## 2.5.0

直接读图时由 read.js 分块缩放，model.js 提取 RGB，OfflineAI.readImage 在工作线程把原始像素交给编入原生库的 mtmd。2B 和 4B 各自独立下载匹配的 F16 视觉投影器。模板和大小限制见 bridge.cpp。标准识别始终走 PaddleOCR。

网页过滤使用 8192 个 int8 权重。在工作区根目录运行 python 合并版/work/ocr_checks/train_web.py 重新训练。导入回归脚本 verify_input_modes.cjs 覆盖网页、粘贴、旧版 Word、像素分块和桥接，需使用测试夹具。没有真机测试时不得将桥接回放当成安卓模型推理。
