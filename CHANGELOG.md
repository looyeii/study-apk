# Changelog

All notable changes to the Course Pocket Android edition will be documented in this file.

## [3.1.0] (versionCode 57) - 2026-12-26

### Added
- **填空题与问答题全链路支持**：新增 `问答题` 题型（含简答、名词解释、论述）与多空填空逐空核对，导入预览支持逐空编辑、多段答案与分点解析保留。
- **跨端进度与题库增量同步**：新增 `PocketSync` / `PocketWindow` 与 `sync.js` / `progress.js`，支持与桌面版双向同步自建题库（含图片与新题型字段）、错题本、收藏与刷题进度。
- **医学英语移动端模块**：新增医学英语词汇复习与遮义自测移动端交互界面（`medenglish_mobile.js` / `medenglish.css`）。
- **PP-OCRv5 Mobile 升级**：移动端离线 OCR 升级至 `PP-OCRv5` 检测/识别权重与医学词典纠错（`medical.json`）。
- **字号调节与做题进度饼图**：设置页支持 13px–20px 正文字号实时预览调节及进度饼图开关。

### Fixed
- 修复旧版学科资源包升级后的哈希兼容与自动恢复逻辑（`LegacyImport` / `CoursePacks`）。
- 修复导入页切换时 WebView 任务被回收的问题，通过独立懒加载 WebView + `ImportService` 前台保活保障大文档识别稳定性。
- 修复深色/浅色主题切换时状态栏与导航栏图标重复刷新及字体闪烁问题。

### Performance
- 静态字体与图片资源启用 `Cache-Control: immutable` 响应头，显著提升章节切换流畅度。
- 在线更新支持 `CRD1` 压缩成员级差分补丁（`ApkDelta.java`），无需每次下载完整 APK。
