# 安全说明

## 签名密钥与口令

- APK 签名口令**不再写入仓库**。构建前设置环境变量：
  ```powershell
  $env:APK_KS_PASS = '<你的口令>'
  # 可选：$env:APK_KS_PATH = '<keystore 路径>'
  python dist/apk_build/build_apks.py
  ```
- 未设置 `APK_KS_PASS` 时构建立即失败并提示，不会使用任何默认口令。
- keystore 文件（`*.keystore` / `*.jks`）已加入 `.gitignore`，请离线备份；丢失后无法再发布可覆盖安装的更新。

## 2026-12 事件记录

旧版 `dist/apk_build/build_apks.py` 曾把签名口令写成明文常量。该字符串已随公开历史扩散，**不能继续使用**：

1. 已改用环境变量注入（本次修复）；
2. 必须用 `keytool -storepasswd` / `-keypasswd` 轮换为新口令，并保持同一密钥对（已安装用户可正常升级）；
3. 不重写公开历史（会让所有 fork/clone 失效）；轮换后旧口令已失效。

## 应用加固

- WebView 只加载内置资源：关闭文件访问、内容访问与跨源文件访问，`file://` 仅允许 `android_asset/`。
- 站外 `http(s)` 链接交给系统浏览器；`javascript:` / `data:` / `intent:` 一律拦截。
- 已移除 `android:usesCleartextTraffic`（应用不需要明文流量）。
- APK 内置字体子集，离线不再 404。

## 报告安全问题

请通过 GitHub Security Advisories 或仓库 Issue 私密反馈，不要公开利用细节。
