# 参与贡献 (Contributing)

欢迎通过 Issue 或 Pull Request 参与改进「课程随身练」Android 移动版！

## 开发流程

1. Fork 本仓库并创建特性分支（如 `feat/xxx` 或 `fix/xxx`）。
2. 修改 Java / Web / Python 构建脚本后，在本地运行语法与结构校验：
   - JavaScript 语法检查：`node --check <改动文件>`
   - Python 语法检查：`python -m py_compile scripts/build_apk.py`
   - 若配置了 Android SDK 与 JDK 17+，运行 `python scripts/build_apk.py` 验证 APK 构建与签名校验通过。
3. 提交清晰的 Commit Message（推荐 Conventional Commits：`feat:`、`fix:`、`perf:`、`docs:`、`chore:`）并发起 Pull Request。

## 贡献规范与安全红线

- **严禁提交**任何 Android 签名密钥（`.keystore` / `.jks` / `.p12` / `password.txt`）、个人 API Key、账号令牌或 `.env` 文件。
- **严禁提交**受版权保护的商业或机密试题原件、课程包压缩包及历史构建日志。
- 涉及 OCR、分题模型或 JNI 推理改动时，请确保无数据泄露并在 PR 描述中附带测试结果与设备信息（Android 版本 / ABI）。
