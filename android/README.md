# MaaNTE Android 移植

本目录把桌面版 MaaNTE 接到 **MaaFramework 的 Android 原生运行时**上，产物是一个可直接安装的 APK，不需要电脑、模拟器或 Termux。

## 架构

```
┌─────────────────────────────────────────────┐
│ MaaNTE Android APK                          │
│                                             │
│  MaaFwApp (Kotlin/Compose, AGPL-3.0)         │
│    ├─ PI 任务界面 / 配置 / 日志              │
│    ├─ Shizuku / Root 特权服务                │
│    └─ 1280x720 虚拟副屏 (VirtualDisplay)     │
│                                             │
│  libMaaFramework.so  v5.16.1                │
│  libMaaAndroidNativeControlUnit.so          │
│         ↕ AgentClient / AgentServer socket  │
│  CPython 3.13.15 + maafw 5.16.1             │
│    ├─ agent/ (MaaNTE 自定义动作)             │
│    ├─ OpenCV 4.11 / onnxruntime 1.31        │
│    └─ Pillow / requests / mido / ...         │
└─────────────────────────────────────────────┘
```

- 宿主来自 [MaaFwApp](https://github.com/Aliothmoon/MaaFwApp)：`build_android.py` 按固定 commit `1736e50dee` 拉取到 `android/host/`（构建产物、不入库），再应用 `android/host-patches/maafwapp-1736e50dee.patch` 中的少量 MaaNTE 改动（TouchKeyMap、包名、前台提示等）。
- Python 运行时来自 [MaaAgentCoreAndroid](https://github.com/Aliothmoon/MaaAgentCoreAndroid)（CPython 3.13.15 + `maafw` 5.16.1）。
- MaaFramework 固定为 **v5.16.1**，与 MaaNTE 的 `requirements.txt` 和 Python binding 对齐。
- Android 控件由 MaaFwApp 的 `MaaAndroidNativeControlUnit` 实现：截图、触控、按键都通过 Shizuku（或 Root）注入，不依赖外部 `adb` 进程。
- 后台模式会创建一个 **1280×720 / 240dpi** 的虚拟副屏，等价于桌面教程里用 ADB 创建的副屏；游戏在副屏中运行，不影响主屏。
- 新增了一个仅 Android 可见的「启动游戏」任务，通过 `StartApp` 启动 `com.hottagames.yh.laohu`；这是 MaaFwApp 后台模式的必需入口。

## 输入映射：全部走触摸

Android 客户端不响应注入的键盘事件，因此宿主里的 `KeyCodeMapper` 已删除，改为 `TouchKeyMap`：

- `W/A/S/D` 或方向键：在屏幕左下角生成浮动摇杆，中心 `(220,570)`、半径 90；按住时持续移动，松开或改变方向时更新触点。
- `D/F/J/K`（仅在音游动作期间）：映射到四条判定线，位置取自 `rhythm_config.json` 的 `center_x_frac` / `judge_line_y_frac`，支持多指同时击打。
- `Alt/Shift/Ctrl`：直接忽略。桌面 pipeline 里的 Alt+Click 在去掉 Alt 后自然退化为普通触摸点击。

大世界按键（已按实机截图标注）：

| 按键 | 功能 | 坐标 |
|---|---|---|
| `F1` | 探索指南 | `(833,44)` |
| `F2` | 历练奖赏 | `(893,44)` |
| `F3` | 集市 | `(965,44)` |
| `F4` | 活动 | `(1028,44)` |
| `F5` | 都市大亨（左上角右上） | `(233,41)` |
| `B` | 背包 | `(1089,44)` |
| `C` | 角色 | `(1149,44)` |
| `Esc` | 菜单 / 关闭（右上角手机图标） | `(1219,44)` |
| `J` | 任务（左上角左下） | `(45,155)` |
| `M` | 地图（左上角小地图中心） | `(118,105)` |
| `Enter` | 聊天（左下角） | `(60,665)` |
| `T` | 快捷道具（血条右侧） | `(780,665)` |
| `1/2/3` | 角色切换（右侧从上到下） | `(1160,150)` / `(1160,240)` / `(1160,330)` |
| 鼠标左键 | 普通攻击（右下从右往左第 2 列） | `(1022,572)` |
| `Q` | 大招（第 3 列上） | `(925,520)` |
| `E` | 技能（第 3 列下） | `(920,640)` |
| `R` | 武器技能（最左列上） | `(850,477)` |
| `G` | 瞄准（最左列下） | `(842,573)` |
| `Space` | 跳跃（最右列上） | `(1127,517)` |
| `Shift` | 闪避（最右列下） | `(1127,637)` |
| `F` | 交互 / 拾取 | `(822,394)`（待校准） |

最左列的 `R`（武器技能）和 `G`（瞄准）只有部分角色/武器会显示；没有这列按钮时，这两个键不会出现在 HUD 上。其余键位是所有角色共用的。

### 调试：PI 热更新（优先，不重装 APK）

纯 pipeline / task / locale 改动优先走 PI 热更新：

1. 把修改后的 `resource/tasks/*.json`、`resource/base/pipeline/*.json`、`resource/locales/interface/*.json` 推到设备 `files/pi/` 对应目录。
2. App → 任务 →「快捷选项」→「重新加载项目」。
3. 再启动任务；任务级 `pipeline_override` 会通过 `MaaTaskerPostTask` 生效，不需要重装 APK。

注意：`MaaRunner` 按 `resourcePaths` 缓存 `MaaResource`。如果改的是基础 pipeline 且「重新加载项目」后仍未生效，再强制停止 App 或重装 APK。新增 agent Python 代码/原生库时也需要重装或重启 agent。

手机菜单（右侧面板）没有关闭按钮，`SceneMenu` 改用 `phone_menu_exit` 自定义动作，在面板外左侧 `X<850、Y 任意` 区域随机点击关闭（MaaFW Click target `[0,0,850,720]`，失败时全区域随机兜底）；桌面端该动作仍然发送 Esc。启动/登录/资源校验阶段不再触发 Esc，而是由 OCR 节点等待，避免在加载和登录页反复点右上角。

全屏菜单的右上角关闭按钮使用 `close_button_click`：识别 Windows 端的 `CloseButton` 模板后，Android 点击识别框中心右上偏移约 `(+11,-13)` 的 `(1208,33)`，桌面端点识别框中心。活动界面的 X 就按这个点标注。

### 大世界判定（Android OCR）

桌面版 `InWorld` 用右上角/任务图标模板，但 Android HUD 与 PC 模板差异较大（实测 NCC 0.15/0.33），会让启动任务超时。Android 增加纯 OCR 判定：

- `InWorldPing`：左下角延迟文本，ROI `[0,675,275,45]`（覆盖整段 UID+延迟，兼容前台/后台布局偏移），识别 `ms`
- `InWorldUidPing`：`UID` 和延迟文本同时命中，排除只有 UID 的菜单界面
- `InWorldHp`：血条数字正则，ROI `[580,675,220,45]`

`InWorld` 改为 `InWorldDesktop` / `InWorldPing` / `InWorldUidPing` / `InWorldHp` 的 Or；v6 实测启动任务 **1分27秒完成**。

音游动作开始时会向宿主发送两个内部标记键（250/251）切换到四轨触摸模式，结束时恢复世界模式；这两个键不会进入游戏。

### 启动/登录：OCR 优先

Android 启动阶段（HOTTA Logo、健康游戏忠告、资源校验、登录、账号选择）没有键盘等价物，`Interface/Scene/Scene.json` 里新增了纯 OCR 的公开节点，排在旧的模板识别和 `Esc` 兜底之前：

| 界面 | OCR 区域 | 行为 |
|---|---|---|
| HOTTA STUDIO Logo | `[380,200,560,240]` | 等待，不操作 |
| 健康游戏忠告 | `[300,180,680,320]` | 等待，不操作 |
| 资源校验/更新中 | `[1000,630,270,80]` | 等待，不操作 |
| 登录页「进入游戏/开始游戏」 | `[400,550,480,140]` | OCR 识别后直接点击识别框中心 |
| 账号选择「登录」 | `[425,381,429,46]` | 点击 `(640,404)`；ROI 故意避开「其他登录方式」 |

登录页的「进入游戏/开始游戏」直接使用 OCR 识别框点击（`Click` 不带 `target`）。账号选择节点只框住“登录”按钮，不会匹配到“其他登录方式”里的“登录”二字。

已确认 Android 系统返回键会弹出「是否退出游戏？」对话框，因此 `Esc` 不再注入 `KEYCODE_BACK`，也不注入任何键盘事件。

## 构建

环境要求：

- Windows 10/11、JDK 17、Android SDK（platform 37.0、build-tools 37.0.0）
- NDK **28.2.13676358**、CMake **3.22.1**
- Python 3.10+（构建脚本本身用）

安装 SDK 组件：

```powershell
sdkmanager "platforms;android-37.0" "build-tools;37.0.0" "ndk;28.2.13676358" "cmake;3.22.1"
```

从仓库根目录执行：

```powershell
python android/build_android.py
```

首次构建会自动下载并缓存：

- MaaFwApp 宿主源码（固定 commit `1736e50dee`，并应用 `android/host-patches/` 补丁）
- MaaFramework Android aarch64 v5.16.1
- CPython agent core（arm64-v8a）
- OCR / 分类 / 导航模型
- OpenCV、onnxruntime、Pillow 的 Android arm64 wheel

产物默认复制到仓库同级 `product/MaaNTE-Android-debug.apk`：

```text
MaaNTE-Android/
├─ work/          # 本项目（MaaNTE fork）
└─ product/
   └─ MaaNTE-Android-debug.apk
```

常用参数：

```powershell
python android/build_android.py --skip-download   # 复用 android/.cache
python android/build_android.py --skip-agent      # 复用 android/agent-dist
python android/build_android.py --skip-prepare    # 复用 android/pi
python android/build_android.py --output-dir D:\out
```

只重新打包 APK（首次 `build_android.py` 已生成 `android/host/`，模型、Python runtime、native libs 都已就绪时）：

```powershell
cd android/host
.\gradlew.bat :app:assembleDebug
```

## 安装与首次使用

1. 安装 APK；包名 `org.maante.android`。
2. 打开 Shizuku，通过无线调试或 Root 启动服务；在 MaaNTE 的「权限管理」里授权。
3. 建议把游戏加入电池白名单，允许通知和后台运行。
4. 在「任务」页点「添加任务」，勾选「启动游戏」，确认添加后点「开始任务」。
5. 首次运行会解压 43 MB 资源和约 130 MB Python runtime，稍等片刻；之后启动会快很多。

## 已验证

- 设备：Xiaomi 25091RP04C，Android 17（API 37），arm64-v8a
- APK 安装、PI 解析、任务分组、1280×720 虚拟副屏创建均正常
- Python runtime 内 `numpy 2.3.2`、`cv2 4.11.0`、`onnxruntime 1.31.0`、`Pillow 11.0.0`、`requests`、`mido`、`websockets` 导入正常
- `agent/main.py` 在 Android 上跳过 venv/pip，直接连接 AgentServer
- 「启动游戏」任务在虚拟副屏上成功启动 `com.hottagames.yh.laohu`

## Android 差异与限制

| 功能 | 状态 | 说明 |
|---|---|---|
| 启动游戏（`StartGame`） | ✅ | 启动游戏并等待进入大世界；更新/大版本重启提示适配待补 |
| 领取奖励（`ClaimRewards`） | ✅ | OCR/固定坐标，活动奖励优先点全部领取；任务入口在 Android 自动通过 `apply_platform_pipeline_overrides` 注入平台覆盖，桌面端直接放行 |
| 家具领取（`Furniture`） | ✅ | 一键领取/赋能总览流程；任务入口在 Android 自动注入平台覆盖，桌面端直接放行 |
| 领取一咖舍收益（`WithdrawMoney`） | ✅ | 上游 v1.7.1 OCR ROI/延迟修复已合并；任务入口在 Android 自动注入长按兜底与 `withdraw_money_claim`，桌面端保留原 `确认收益 → 补货/商品列表` 流程 |
| 即刻落槌系列（`BidKingGiveUp` / `BidKingIncome` / `BidKingHammer`） | ✅ | 摆烂放弃 / 领取收益 / 自动即刻落槌 |
| 旧「自动拍卖之王」（`BidKing`） | 🗑️ 已移除 | 功能已整合进即刻落槌系列；旧任务配置、Pipeline、模板与界面文案已删除 |
| 钓鱼任务（新）（Android `FishAndroid`；桌面端 `FishNew`） | ✅ | 小地图视觉寻路 + 今日推荐钓点路线 + 交互/抛竿/控条；Android 专属 override 独立在 `FishAndroid.json`，不污染桌面端 `FishNew`；2026-12-26 湛望角钓点实机跑通上鱼 |
| 自动物流派遣（`LogisticsDispatch`） | ✅ | 都市闲趣 → 同城派送 → 全部结算 + 按星数优先自动派司机 + 无任务尝试刷新 + 上限退出；刷新实际点击分支待每日重置回归 |
| 贝果灌水（`BagelSpamAndroid`） | ✅ | 拍照/保存/发布 + InputText；上游 `BagelSpam` 桌面任务仍仅 `Win32-Front` |
| 虚拟副屏 / 后台模式 | ✅ | MaaFwApp VirtualDisplay，1280×720@240dpi |
| 移动/交互/返回等按键 | ✅ | 移动/交互为触摸；返回点右上角关闭按钮，启动/登录阶段由 OCR 等待 |
| 启动/登录/账号选择 | ✅ | 纯 OCR 节点，不依赖模板比对；账号弹窗只点「登录」 |
| 超强音（`Rhythm`） | ✅ | 四轨 D/F/J/K 触摸映射 + 自动选曲 / 自动连打；自动调整游戏时间（手机 → 时间系统，沿表盘圆环弧线拖动滑块、等昼夜快进动画结束后确认）；传送到喷泉电话亭后沿实走路线（电话亭广场 → 楼梯 → LiveHouse 门口窄门 → 大厅 → 鼓台）寻路进入；结束点 X 回大世界 |
| 自动做咖啡（平民版，`MakeCoffeeLite`） | ✅ | 不在柜台/选关页时自动传送到绘空町·维特海默塔并沿 `CoffeeNavigation.json` 走到一咖舍柜台，跑跳翻进柜台交互区（`coffee_vault_counter_android`）→ 点「店长特供」→ 1-1「新品练习!」→ 开始营业 → 三道菜（Android 按用户蓝框中心点击，选料2/确认延迟加长适配后台低帧率）→ `star.png` 模板达标（ROI `[1172,108,45,125]`，阈值 0.85）→ 左上退出 → 领取「领取」→ 循环；失败经 `MakeCoffeeLiteFail` 上报失败；2026-12-28 连续 8 轮实机通过（单轮约 33 秒），自动寻路+翻柜台实机通过 |
| 钓鱼任务（旧 `Fish`） | ❌ | 仅保留桌面端；Android 任务页显示「不支持该任务」，只开放 `FishAndroid` |
| 未移植 / 不移植任务 | ❌ | 任务页灰显并标注「不支持该任务」：自动做咖啡（标准版）/ 安魂曲、自动排球系列、泯除方块、抚摸、魔女占卜、自动捡钱包、自动命中幸运星、自动演奏、粉爪大劫案、喷泉打卡、音频闪避、在线地图导航、AutoFScroll、数据集采集、实时辅助、角色都市特技记录 |
| 更新检查 | ⚠️ | PI 的 MirrorChyan rid 是桌面包，Android 包会提示“resource not found”，不影响任务 |

未在 Android 上开放的任务仍保留在项目里：控制器列表中没有 `Android`，Android「添加任务」页会灰显并标注「不支持该任务」，桌面版不受影响。

## 源码改动说明

- `android/host-patches/maafwapp-1736e50dee.patch`：MaaFwApp 固定 commit `1736e50dee` 上的 MaaNTE 改动补丁，由 `build_android.py` 在拉取宿主后自动应用：`build-logic` 包名 `org.maante`、`floatingx-compose` 依赖与 Gradle/AGP 配置；`bridge/TouchKeyMap.java`（Windows VK → 触摸/摇杆映射，供 `ClickKey`、`KeyDown`、`KeyUp` 使用，不注入键盘事件）；`bridge/InputControlUtils.java`（`keyDown`/`keyUp` 改为调用 `TouchKeyMap`，删除了系统 Back 注入）；`DriverClass.java`/`SessionViewModel.kt`/`HomeScreen.kt`/文案及 `scripts/build_agent_bundle.py`（agent-core tag/镜像）的小改动。
- `assets/resource/base/pipeline/Interface/Scene/Scene.json`：新增启动/登录/账号选择的 OCR 公开节点，并排在旧模板识别和 Esc 兜底之前。
- `agent/custom/action/Common/click.py`：`click_override` 支持 `android_target`，登录页在 Android 上点「进入游戏」按钮中心，桌面端仍点 OCR 文字。
- `assets/interface.json`：新增 `Adb` 类型的 `Android` 控制器。
- `assets/resource/tasks/*.json`：给可在 Android 运行的任务追加 `Android` 控制器；钢琴/Tetris/排球/桌面 `BagelSpam` 等只保留桌面控制器，Android 贝果使用独立 `BagelSpamAndroid.json`（触摸+OCR+InputText）。
- `assets/resource/tasks/StartGame.json` + `base/pipeline/Common/StartGame.json`：启动游戏任务。
- `agent/main.py`：Android 跳过 venv 和 pip，直接使用打包运行时。
- `agent/custom/action/rhythm/feats/play.py`：音游开始时切换四轨触摸模式，结束时恢复世界模式。
- `agent/custom/action/rhythm/feats/android_prepare.py`：超强音 Android 进入准备（调时间 → 检查当前视角交互提示 → 传送喷泉电话亭 + 等落地定位确认 → 本地寻路到鼓台 → 转镜头找「超强音」提示进入选曲）与退出（`rhythm_exit_android` 关闭选曲界面回大世界）。
- `agent/custom/action/Common/game_time.py`：手机「时间系统」自动调到安全游玩窗 03:00–11:00 的 08:00（游戏时间约 1 游戏小时/分钟；手机菜单图标模板识别；表盘以 `(639,340)` 为圆心、实测滑块半径，**只响应顺时针圆环拖动**，用分段约 7° 的短 swipe 链拨动；点击确认后等数秒昼夜快进动画结束再读时间/关闭）。
- `assets/resource/routes/RhythmNavigation.json`：超强音实走路线（23 个点：电话亭 → 出口贴左细路径 → 广场 → 楼梯 → 门口窄门 → 大厅途径点4 → 鼓台）。
- `agent/custom/action/Navi/map_locator.py`：Android 邻域搜索半径收紧到 96、局部阈值 0.70，避免小地图被覆盖物干扰时跳到远处相似街区。
- `agent/custom/action/Navi/waypoint_navigator.py`：新增 `skip_initial_turn`（传送落地首帧不按不可靠朝向读数转向）与 `stuck_jump_enabled`（超强音寻路关闭卡住跳跃，避免爬墙翻出路线）。
- `agent/custom/action/rhythm/feats/repeat_decision.py`：活力消耗 OCR 合并全部文本块；Android 连续演奏经 `RhythmReenter` 重新点击鼓台入口。
- `assets/resource/base/pipeline/Rhythm/Rhythm.json`：新增 `RhythmReenter` / `RhythmExit` / `RhythmFail`；失败路径经 `rhythm_fail_android` 返回失败，App 正确显示任务失败。
- `assets/resource/base/image/Common/Button/TimeSystemApp.png`：手机菜单「时间系统」图标模板。
- `agent/custom/action/auto_piano/*`：Windows API 延迟加载；Android 当前不开放自动钢琴。
- `agent/custom/action/SoundTrigger/SoundListener.py`：桌面音频依赖变为可选。
- `agent/custom/action/__init__.py`：保持上游静态导入，仅新增 Android 分支新增动作模块的 import；桌面专属依赖在 `SoundTrigger/SoundListener.py`、`auto_piano/maa_keyboard.py`、`pinkpaw/pinkpaw_core3.py` 内做可选导入/守卫。
- 自动做咖啡（平民版）：`assets/resource/base/pipeline/AutoCoffee/MakeCoffeeLite.json` 新增 `AutoMakeCoffeeLitePlatformEntry`（桌面端放行），`assets/resource/tasks/MakeCoffeeLite.json` 启用 `Android` 控制器；`agent/custom/action/Common/platform_overrides.json` 新增 `make_coffee_lite` profile（店长特供/开始营业/新品 ROI、9 个蓝框中心点击、选料延迟加长、`star.png` ROI、领取 ROI、失败收尾 `MakeCoffeeLiteFail`、自动传送 `huikongtingtower` + 寻路 + 翻柜台 `MakeCoffeeAndroidVaultCounter` + 到柜台点击 `MakeCoffeeAndroidEnterShop`）；`agent/custom/action/AutoCoffee/auto_make_coffee_lite.py` 增加 Android 退出按钮 `[41,19,30,34]`、直接滑动选关列表、跳过按 F、`coffee_fail_android` 失败收尾、`coffee_vault_counter_android` 跑跳翻柜台；`assets/resource/routes/CoffeeNavigation.json` 记录维特海默塔落点到一咖舍柜台的 10 点实走路线；`android/scripts/apply_port_patches.py` 将 `MakeCoffeeLite.json` 从 Android 禁用列表移出。

所有可重复应用的改动都集中在 `android/scripts/apply_port_patches.py`（以及宿主补丁 `android/host-patches/`），上游同步后重新执行即可。

## 许可

- MaaNTE：AGPL-3.0-only
- MaaFwApp / MaaAgentCoreAndroid：AGPL-3.0
- MaaFramework：LGPL-3.0

构建时拉取的 MaaFwApp 保留其 `LICENSE` 与上游说明；分发 APK 时请同时遵守上述许可证。
