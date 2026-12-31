# Dale Desk · macOS

当前分支为 mac。Windows 版请看 [main](https://github.com/Dale-D-A/DaleDesk/tree/main)。

给 IB 学生的中文桌面学习助手。打开首页可以看今天的课、下一节课、作业和待办。数据默认保存在这台 Mac 上。

## 启动

优先支持 Apple Silicon。进入 GitHub 的 Actions → macOS，选择成功的构建，下载 DaleDesk-Apple-Silicon，解压两层后将 DaleDesk.app 移入应用程序。测试构建未做 Apple Developer ID 签名或公证。如果系统拦截，建议审阅源码后用下面的方法运行。

使用 Python 3.11 在项目目录执行以下命令。

~~~sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python smoke.py
python desk.py
~~~

本地打包请在同一环境安装 PyInstaller 6.12 或更新的 6.x 版本，再运行 `python -m PyInstaller --noconfirm DaleDesk.spec`。输出在 dist/DaleDesk.app。

## 第一周怎么用

- **课表** 首次启动显示虚构示例。点顶部文件夹 → 导入课表 Excel。使用 .xlsx 的第一张工作表，B1 到 L1 填 11 个时间段，例如 08:00-08:45，G 列留作午休。A2 到 A6 填星期一到星期五。课程填在 B2 到 L6，连堂可以横向合并，末尾三位数字表示教室。绿色表示正在上课，蓝色表示下一节。
- **日程** 点同步，粘贴自己学校的 ManageBac 学生日历 HTTPS 订阅链接。支持学校子域名下的 /student/events/token/ 链接。详情仅覆盖订阅提供的字段，附件需在学校原页查看。再进入文件夹菜单设置订阅，留空确认即可断开。也可直接编辑「原表」中的本地 Markdown 表格，每行形如 `|2030-10-01 16:00|物理报告|交初稿|`。
- **文件分类** 首次扫描只登记已有下载。新文件稳定后显示建议，确认才复制到应用资料下的 IB/IB G11。原件保留。可暂停检测。
- **课堂录音** 先征得许可，点击麦克风即可按课表匹配课程，再点一次结束。调休时可展开设置改课程、日期或导入音频。窗口内可用 ⌘1–4 切页、⌘R 刷新、⌘⇧R 切换录音。首次转写从 Hugging Face 下载 faster-whisper base 模型，音频在本机处理。笔记本里可复制材料给自己选择的 AI，粘回结果并导出 Markdown 或 PDF。
- **邮箱** 默认不连接。点邮箱，选择服务，点击连接。学校邮箱使用网易企业邮 imap.qiye.163.com，163 邮箱使用 imap.163.com，都走 TLS 993，需要先开通 IMAP 并生成客户端授权码。请先确认学校使用这家服务。Gmail 需自行在 Google Cloud 启用 Gmail API，创建桌面应用 OAuth 客户端，选择下载的 JSON，再在浏览器授权 gmail.readonly。测试模式下可能需要重新授权。不要把 JSON 放进仓库。
- 运行中每 15 分钟刷新已连接账号。学校邮箱显示最近 100 封，163 邮箱显示最近 30 封收件箱邮件的标题、发件人和时间，Gmail 显示最近 15 封的标题、发件人和可用摘要。按邮箱切换，使用本机规则挑选学业、学校通知、校内外活动与验证码，并隐藏常见促销。筛选可能漏掉重要邮件，请定期核对原收件箱。双击邮件可按需只读加载正文，HTML 转为文字。整封邮件含附件上限 16 MiB。选中后点底部「加入待办」保存标题，验证码除外。没有发信、删除、附件下载或全量历史同步。断开会清除本机凭据和摘要，服务端授权可在相应账号后台撤销。

## 数据和权限

资料目录为 `~/Library/Application Support/DaleDesk`。日历订阅与邮箱凭据存入 macOS 钥匙串。日历缓存、待办、录音、笔记及下载记录为普通本地文件。邮件列表只保留在内存，主动添加的待办会保存。允许下载文件夹权限才能检测文件，录音需要麦克风权限。首次启动会建立资料文件夹。关闭主窗口后可从菜单栏退出。

## 开源

程序采用 GPL-3.0-only，见 LICENSE。图标来自 Lucide 0.468.0，许可见 art/package/LICENSE。背景为梵高 1889 年的《星月夜》。邮箱连接方式参考 Attention MCP 的公开说明，无需其服务器或 MCP 环境。第三方库及模型遵循各自许可证。
