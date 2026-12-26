# 安全与隐私说明 (Security Policy)

## 应用与数据安全设计

- **严格 WebView 隔离**：应用前端全部托管于虚拟本地域 `https://appassets.androidplatform.net/`，关闭 `allowFileAccess`、`allowContentAccess` 与混合内容，并对所有本地资源路径做规范化与防穿越检查。
- **离线优先**：未主动启用云端识图、云端同步或在线更新时，所有导入文档、图片、OCR 结果与刷题记录均仅保存在本机应用私有目录中。
- **模型与更新完整性校验**：在线 OTA 更新（`AppUpdates.java`）强制校验证书签名一致与 SHA-256；端侧 GGUF 模型（`OfflineAI.java`）下载完成后逐文件校验长度与 SHA-256。
- **签名密钥保护**：正式版发布签名文件（`.p12` / `.jks`）与密码严禁提交至代码仓库，仅通过本机环境变量在打包阶段注入。

## 漏洞反馈

如发现安全漏洞（如 WebView JSBridge 越权、FileProvider 路径泄露、更新校验绕过或敏感信息泄露），请勿在公开 Issue 中直接披露利用细节，建议通过 GitHub Security Advisories 私密反馈。
