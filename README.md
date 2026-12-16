# Antiempty Desk

Antiempty Desk（以下简称“本软件”）基于开源项目 Anki（GNU AGPLv3）与 FSRS 算法构建，遵循 **AGPL-3.0** 协议。

本软件是一款面向 Windows 桌面端的外语单词与短语学习软件（当前版本 `v1.1.0`），重构了 Anki 原版交互逻辑与界面设计，并在优化全局算法的同时增加了一些新的功能，以实现更精准的科学记忆调度和更现代化的使用体验。

本软件完全开源免费，如有学习需求可前往：[https://github.com/Nonnametester/Antiempty-Desk](https://github.com/Nonnametester/Antiempty-Desk)，以便调用代码、查看往期版本，或者提交 Issue。

---

## 产品特性

- **现代化界面与交互重构**：全面统一浅色 / 深色双主题，重构首页学习清单、已完成词库页（「重刷一遍」+ 今日已学/明日计划/全部单词速览）、学习节奏与高级 FSRS 参数、生词本与三维掌握度统计、词库浏览器与错词回炉等实用功能。
- **原生支持九种目标语言学习**：目前本软件原生支持英文（en）、德文（de）、法文（fr）、俄文（ru）、中文（zh）、日文（ja）、韩文（ko）、西班牙文（es）与阿拉伯文（ar）的学习、导入与按语言自动排序。
- **记忆调度与学习计划优化**：结合 FSRS 稳态复习负荷模型与全局三维熟练度算法调优，提升画像分析与每日配额建议精准度，以提供更好的学习效果。
- **独立桌面发行**：面向 Windows 桌面端构建，默认关闭自动更新与数据同步机制以增强稳定性，如有需要，可自行配置。
- **界面语言支持**：简体中文（zh_CN）、繁体中文（zh_TW）、英文·English（en_US）、德文·Deutsch（de_DE）、法文·Français（fr_FR）、俄文·Русский（ru_RU）、日文·日本語（ja_JP）、韩文·한국어（ko_KR）、西班牙文·Español（es_ES）、阿拉伯文·العربية（ar_SA）

---

## 获取与使用

1. 前往仓库页面 [https://github.com/Nonnametester/Antiempty-Desk](https://github.com/Nonnametester/Antiempty-Desk) 下载对应版本的安装包。
2. 在 Windows 环境下完成安装或运行构建后的程序。注意：目前尚未测试Windows 11 26H2版本之前的运行兼容性。
3. 如需从源码自行构建与运行修改版本，请参考仓库中的构建说明与依赖配置。

---

## 反馈与参与

- **往期版本**：可在仓库 Releases / 历史提交中查看与下载往期版本或查看源码。
- **提交 Issue**：使用中遇到 Bug，或有交互、功能相关的想法与建议，欢迎通过 GitHub Issues 反馈。当前正处于早期开发与测试阶段。
- **支持作者**：如本产品对你有所帮助或者你愿意，欢迎点亮Star进行支持，感激不尽。

---

## 开源协议

本项目基于 GNU AGPL-3.0 协议开源（`LICENSE` 文件）。由于上游 Anki 采用 AGPLv3 协议，本项目及后续任何修改版本同样须遵守 AGPL-3.0 的相关条款。
本软件为独立桌面衍生发行版，与 Anki 官方团队及 AnkiWeb 服务无官方隶属关系，请勿将本软件混淆为 Anki 官方版本。
用户自行导入的词库与音频资源版权归原权利人所有，请仅用于个人学习用途。
---

## 仓库目录结构

```text
Antiempty-Desk/
├── LICENSE                      # GNU AGPL-3.0 完整协议原文
├── NOTICE.txt                   # 上游 Anki / FSRS Helper 声明与修改说明
├── README.md                    # 项目说明与构建指南
├── .gitignore                   # Git 忽略规则
├── src/
│   └── sequoia_spelling/        # Antiempty Desk 核心插件源码与界面资源
└── tools/
    ├── launcher.cs              # Windows 原生启动器源码（编译生成 AntiemptyDesk.exe）
    ├── build_release.py         # 绿色发行版 / OTA 热更新包 / GitHub 源码包构建脚本
    ├── run_release.ps1          # 一键构建脚本
    └── 打包分发.bat              # Windows 双击构建入口
```

---

## 从源码构建（Windows）

1. **准备 Anki 运行时**：获取开源 Anki 26.11 Windows 运行时目录，将其放置在项目根目录的 `runtime/` 文件夹下（同时保留 `runtime/AntiemptyDesk.exe` 或 `runtime/anki.exe`）。
2. **部署插件源码**：将本仓库中的 `src/sequoia_spelling/` 复制到 `data/addons21/sequoia_spelling/`。
3. **编译原生启动器 `AntiemptyDesk.exe`**（使用 Windows 自带 .NET Framework `csc.exe`）：
   ```powershell
   C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /optimize+ /win32icon:src\sequoia_spelling\app_icon.ico /out:AntiemptyDesk.exe tools\launcher.cs
   ```
4. **打包发行版与热更新包**：
   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\run_release.ps1
   ```
   构建完成后，`release/` 目录将生成：
   - `AntiemptyDesk_v1.1.0.zip`：面向普通用户的 Windows 绿色免安装发行版
   - `AntiemptyDesk_v1.1.0_source.zip`：纯净源码压缩包（可直接附于 GitHub Releases）
   - `update_v1.1.0.zip` 与 `version.json`：插件 OTA 增量热更新包与清单
   - `SHA256SUMS.txt`：发行文件 SHA-256 校验值

## 支持作者 请作者喝杯咖啡/ Support the Author

Antiempty Desk 遵循 GNU AGPL-3.0 协议完全开源免费，所有功能均免费提供无任何限制。如果本软件对你的生活学习有所帮助，欢迎支持作者持续维护与迭代：

- **爱发电（国内网页赞助）：** https://afdian.com/a/TeCyad
- **Ko-fi (International / Buy Me a Coffee)：** https://ko-fi.com/TeCyad

<table>
  <tr>
    <td align="center">
      <img src="assets/docs/sponsor_wechat.png" alt="微信赞赏码" width="210" /><br />
      <sub>微信赞赏</sub>
    </td>
    <td align="center">
      <img src="assets/docs/sponsor_alipay.png" alt="支付宝收款码" width="210" /><br />
      <sub>支付宝赞赏</sub>
    </td>
  </tr>
</table>
