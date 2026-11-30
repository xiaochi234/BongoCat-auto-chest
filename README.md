# BongoCat Auto Chest

Windows 下的 [Bongo Cat](https://store.steampowered.com/app/3419430/Bongo_Cat/) 宝箱自动领取脚本：屏幕模板识别、多宝箱独立冷却、防睡眠/屏保，单文件主程序，仅依赖 OpenCV / Pillow / NumPy。

## 功能特性

- **模板图像识别**：截取游戏窗口区域（定位失败自动退回全屏），匹配宝箱图标并点击，支持任意多张模板（普通宝箱、表情宝箱等）。
- **独立 30 分钟冷却**：每张模板单独计时，点掉一个不影响另一个。
- **双宝箱同屏分轮领取**：每轮只点一个，确认消失后下一轮再点另一个，避免开箱奖励弹窗遮挡导致第二点落空。
- **确认才计时**：点击后复查宝箱是否消失，消失才开始冷却；未点中下一轮自动重试，连续 5 次未点中暂停该宝箱 30 分钟，防止反复误点。
- **防待机/屏保**：阻止系统自动睡眠和显示器关闭，定时鼠标微动 1 像素重置屏保计时，不按键、不点击游戏。
- **安全退出**：运行中按 `Esc` 停止，退出后系统电源设置恢复原样。

## 快速开始

### 方式一：免安装 exe（普通用户）

1. 在 Releases 下载 `BongoCat-auto-chest-windows.zip`，解压到一个**纯英文路径**的文件夹（不要只单独抽出 exe，模板图和配置要和 exe 放在同一文件夹）。
2. 打开 Bongo Cat，双击 `BongoCatAutoChest.exe`。
3. 运行中按 `Esc` 退出；`config.json`、`templates/` 与 exe 同目录，可自行修改。

### 方式二：从源码运行

环境：Windows 10/11，Python 3.10+。

```powershell
git clone https://github.com/xiaochi234/BongoCat-auto-chest.git
cd BongoCat-auto-chest
python -m pip install -r requirements.txt
```

仓库已内置两张模板图 `templates/chest.png`（普通宝箱）和 `templates/emote_chest.png`（表情宝箱），通常可直接使用。如果你的显示器分辨率/缩放与内置模板不一致导致识别不到，再按下面步骤重新截取。

### 准备/替换宝箱模板图

1. 打开 Bongo Cat，等宝箱出现在猫咪旁边。
2. 运行 `python grab_screen.py`，回车后 5 秒自动保存全屏截图到 `templates/`。
3. 用画图裁出宝箱本体（背景尽量干净、大小与游戏内一致），另存为 `templates/chest.png`。
4. 有其他种类宝箱时，同样裁一张放入 `templates/`，例如 `emote_chest.png`。

### 启动（源码）

```powershell
python bongo_bot.py
```

启动后立即扫描，之后按 `scan_interval_seconds` 轮询；按 `Esc` 退出。

## 配置项（config.json）

| 字段 | 含义 | 默认值 |
| --- | --- | --- |
| `cooldown_seconds` | 单个宝箱领取成功后的冷却秒数 | 1800 |
| `scan_interval_seconds` | 每轮扫描间隔秒数 | 5 |
| `match_threshold` | 模板匹配阈值；识别不到可降到 0.75，误点则调高到 0.88 | 0.82 |
| `template_dir` | 模板图片目录 | templates |
| `window_process_name` | 游戏进程名 | BongoCat.exe |
| `window_title_keyword` | 窗口标题关键词 | Bongo |
| `fallback_fullscreen` | 定位不到窗口时是否全屏扫描 | true |
| `click.duration_ms` | 点击按下保持毫秒数 | 80 |
| `keep_awake.enabled` | 是否阻止系统睡眠/待机 | true |
| `keep_awake.interval_seconds` | 鼠标微动间隔秒数 | 60 |
| `keep_awake.mouse_nudge_px` | 每次微动像素距离 | 1 |
| `verify_after_click_seconds` | 点击后等待多久复查宝箱是否消失 | 1.5 |
| `dedupe_px` | 多模板命中同一位置在该像素距离内视为重复，只点一次 | 25 |
| `log_file` | 运行日志文件 | bot.log |

## 目录结构

```
BangoCat/
├─ bongo_bot.py        # 主程序
├─ grab_screen.py      # 延时截图工具（制作模板用）
├─ list_windows.py     # 列出可见窗口进程名/标题（排查窗口定位用）
├─ config.json         # 运行配置
├─ requirements.txt    # 依赖清单
├─ templates/          # 宝箱模板图片（已内置两张）
└─ bot.log             # 运行日志（自动生成，不入库）
```

## 从源码打包 exe

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --name BongoCatAutoChest --console `
  --add-data "templates;templates" --add-data "config.json;." bongo_bot.py
```

产物在 `dist/BongoCatAutoChest/`，整个文件夹打包成 zip 分发即可。

## 常见问题

- **识别到宝箱但点击没反应**：
  - 若 BongoCat 是“右键 → 以管理员身份运行”，本程序也要**右键管理员身份运行**；权限不一致时系统会拦截注入的鼠标点击（截图不受影响，表现为日志记了点击、宝箱却不消失）。
  - 查看 `bot.log` 中点击坐标与“指针回读”警告：回读坐标和目标不一致，说明落点被系统/窗口偏移，先确认游戏窗口未被其他窗口遮挡。
  - 点击锚点已落在宝箱本体上；若界面缩放和内置模板差异较大，请按上文重新裁剪模板图。
- **识别不到宝箱**：模板图需清晰、大小与游戏内一致；把 `match_threshold` 调低；确认宝箱未被其他窗口遮挡。
- **点不中/点偏**：查看 `bot.log` 中的点击坐标是否落在宝箱上；必要时重新裁模板。
- **提示“宝箱仍在”**：可能被其他窗口抢了焦点，把游戏窗口置于可见位置。
- **多显示器**：按虚拟屏坐标截图和点击，确保游戏所在显示器处于开启状态。
- **日志中文乱码**：仅是控制台编码问题，不影响运行，用 UTF-8 终端查看即可。

## 免责声明

本项目仅供学习交流，与 Bongo Cat 官方无关。自动化行为可能受游戏更新影响，请自行承担使用风险。

## License

[MIT](LICENSE)
