# Android 触摸映射替代表

> 完整 UI 布局与图标坐标见仓库根目录 `../../UIdescribe.md`。

汇总本轮所有截图/标注后，需要从 Windows 键鼠搬运到 Android 触摸的映射。坐标均为 1280×720。

状态：✅ 已实现；🔧 已实现待下一次打包；⏸ 未移植/暂不启用。

## 0. 鼠标移动分类（移植时必须先判断）

不是所有 `MouseMove` 都是视角移动。先看调用点和参数，再决定触摸方式：

| 类型 | 识别特征 | Android 处理 |
|---|---|---|
| 点位 / OCR 点击移动 | `MouseMove` 到绝对坐标、OCR 框中心、`Click` 前的 move、`Alt+Click`、`click_override` | 直接 touch tap 目标点；不要拖拽 |
| 视角移动 | `post_relative_move`、`dx/dy` 相对移动、`look` / `mouse_move` 管线动作 | `look_relative()` 在 `(640,360)` 拖拽，contact 7；不要变成点击 |
| 拖拽 / 滑动 / 滚动 | `Swipe`、`Scroll`、按住移动、滑条、地图拖动 | touch down → move → up；滚轮用 `android_scroll` |
| 长按 | `LongPress`、按住 duration | touch down → sleep(duration) → up |

原则：**看点位还是看方向**。点到 UI 上的是点击；相对位移或持续拖拽的是视角/滑动。不要把所有 `MouseMove` 统一映射成点击，也不要把点击前的鼠标移动映射成拖拽。

## 1. 大世界通用键

| Windows 输入 | Android 触摸替代 | 状态 |
|---|---|---|
| `W/A/S/D`、方向键 | 浮动摇杆，中心 `(220,570)`，半径 90 | ✅ |
| `Space` | 跳跃 `(1127,517)` | ✅ |
| `Shift` / 鼠标右键 | 闪避 `(1127,637)` | ✅ |
| 鼠标左键 | 普攻 `(1022,572)` | ✅ |
| `Q` | 大招 `(925,520)` | ✅ |
| `E` | 技能 `(920,640)` | ✅ |
| `R` | 武器技能 `(850,477)`（部分角色） | ✅ |
| `G` | 瞄准 `(842,573)`（部分角色） | ✅ |
| `1/2/3` | 角色切换 `(1160,150)` / `(1160,240)` / `(1160,330)` | ✅ |
| `4` | 移动端只有 1/2/3，按 4 当前消费 | ✅ |
| `F1` | 探索指南 `(833,44)` | ✅ |
| `F2` | 历练奖赏 `(893,44)` | ✅ |
| `F3` | 集市 `(965,44)` | ✅ |
| `F4` | 活动 `(1028,44)` | ✅ |
| `F5` | 都市大亨 `(233,41)`（左上区域右上，白色建筑图标） | ✅ |
| `B` | 背包 `(1089,44)` | ✅ |
| `C` | 角色 `(1149,44)` | ✅ |
| `J` | 任务 `(45,155)` | ✅ |
| `M` | 地图 `(118,105)` | ✅ |
| `Enter` | 聊天 `(60,665)` | ✅ |
| `T` | 快捷道具 `(780,665)` | ✅ |
| `F` | 交互 fallback `(885,389)`；有稳定文字时优先 OCR | ✅ |
| `Esc` | 菜单 / 关闭 `(1219,44)`；全屏菜单由 `CloseButton` 模板点击 | ✅ |
| `Alt/Ctrl` | 忽略；Alt+Click 退化为普通点击 | ✅ |
| `Delete` | 仅 BagelSpam（Android 关闭） | ✅ |

### 1.1 手机菜单 App 网格（OCR 点击）

手机端顶栏已有 F1~F5 直达图标（见上表）；右上角手机图标 `(1219,44)` 打开 App 网格，作为直达图标被遮挡或不可用时的兜底。需要兜底时：「点手机图标 → OCR 功能名 → 点文字框」。

| 功能 | OCR 文字 | 网格坐标（1280×720） |
|---|---|---|
| 商城 | 商城 | (907,300) |
| 活动 | 活动 | (1003,300) |
| 都市大亨 | 都市大亨 | (1097,300) |
| 环期赏令 | 环期赏令 | (1187,300) |
| 角色 | 角色 | (907,412) |
| 公告 | 公告 | (1003,412) |
| 呗果 | 呗果 | (1097,412) |
| 时间系统 | 时间系统 | (1187,412) |
| 集市 | 集市 | (907,522) |
| 羁遇 | 羁遇 | (1003,522) |
| 编队 | 编队 | (1097,522) |
| 好友 | 好友 | (1187,522) |

顶栏直达图标优先；若某个直达图标在特定场景被遮挡，再用本网格兜底。

## 2. 启动/登录（OCR，不是按键）

| 界面 | 识别/动作 |
|---|---|
| HOTTA Logo | OCR `HOTTA/STUDIO` → 等待 |
| 健康游戏忠告 | OCR `健康游戏忠告` → 等待 |
| 资源校验 | OCR `资源校验/校验中` → 等待 |
| 登录页 | OCR `进入游戏` → 点屏幕中心 `(640,360)` |
| 账号选择 | OCR `登录`，ROI `[425,381,429,46]` → 点 `(640,404)`；不点「其他登录方式」 |

Android 系统返回键不可用（只会弹退出游戏），完全不注入 Back。

## 3. 关闭/菜单/剧情

| 场景 | 触摸替代 |
|---|---|
| 全屏菜单右上 X | `CloseButton` 模板 → 识别框中心右上偏移 `(+11,-13)`（约 `1208,33`） |
| 手机菜单（右侧面板） | 无 X，点面板外 `(300,360)`（`phone_menu_exit`） |
| 都市闲趣菜单 X | 固定点 `(1083,106)`，关闭菜单回都市大亨 |
| 即刻落槌大厅 X | 固定点 `(1186,47)`，关闭大厅回都市闲趣 |
| 剧情跳过 | 点右上「跳过剧情」`(1216,44)` → 二次确认「确认」`(818,446)`；不再用 Space |
| 剧情其他按钮 | 自动剧情 `(1062,44)`、对话记录 `(1113,44)`、隐藏 UI `(1165,44)` |
| 撤离二次确认 | 「确认撤离」`(770,502)`、「暂不撤离」`(500,502)` |
| 撤离后收益界面 | 等待约 10 秒自动退出，不按键（Windows 也是 3s+7s 等待） |

## 4. 钓鱼循环

```text
交互 → 菜单1（钓鱼准备） → 菜单2（四按钮） → 一阶段 → 二阶段 → 上鱼 → 菜单2
```

| 步骤 | 触摸替代 | 状态 |
|---|---|---|
| 交互（钓鱼） | OCR「钓鱼」→ 点文字框；单条 fallback `(885,389)` | ✅ |
| 菜单1 开始钓鱼 | `(1044,628)` | ✅ |
| 菜单1 关闭 X | `(1205,72)` | ✅ |
| 菜单1 钓竿/鱼饵/商店 | `(902,535)` / `(1107,535)` / `(837,628)` | ✅ |
| 菜单2 渔具商店 | `(902,650)` | ✅ |
| 菜单2 渔获市场 | `(968,650)` | ✅ |
| 菜单2 更换鱼饵 | `(1035,650)` | ✅ |
| 菜单2 开始钓鱼 | `(1125,650)` | ✅ |
| 一阶段上鱼 | `F` → `(1158,640)`（蓝圈出现时；检测沿用 FishGameSign3） | 🔧 |
| 二阶段 A/D | 按住 A `(177,583)` / D `(1100,583)` | 🔧 |
| 上鱼成果 | 继续钓鱼 `(1128,655)`；分享 `(1205,655)` 不用；点空白退出 | ✅ |
| 退出 | 右上 X，默认 fallback `(1208,33)` | ✅ |

钓鱼模式由 `AutoFish` 发送标记 252（一阶段）/254（二阶段）/253（世界）；`TouchKeyMap` 负责 F/A/D/E/R 的触控替代。

## 5. 粉爪大劫案（任务当前 Android 关闭）

| 场景 | 触摸替代 |
|---|---|
| 左上退出 | `(56,35)`（**不是**默认 `1208,33`） |
| 左上地图 / 任务 | `(118,105)` / `(45,155)` |
| 左上收益展示 | 只读，不操作 |
| 右上背包 / 菜单 | `(1149,44)` / `(1219,44)` |
| 屏幕下半部分 | 与主世界完全相同，复用世界映射 |
| NPC 交互列表 | 第一次 F 打开；OCR「我要参加」ROI `[869,313,304,51]` → 点文字框 ≈`(958,332)` |
| 其他交互项 | 有稳定文字就 OCR 后点文字框；采集类 fallback 优先 |
| 强制开启（门/保险柜） | OCR「强制开启」或 fallback `(887,388)` |
| 开门 | OCR「开门」或 fallback `(887,389)` |
| 前往楼层 | OCR 前缀「前往」，不写死楼层 |
| 撤离点 | OCR 后缀「撤离点」；指定点用完整编号；失效点文字相同但**暗灰**，需颜色/高亮区分 |
| 剧情跳过 | 见第 3 节 |

PinkPawHeist 当前在 Android 关闭；这些映射留给重新启用时使用。

## 6. 鼠标操作替代

| Windows 鼠标 | Android 替代 | 状态 |
|---|---|---|
| `Click`（模板/坐标） | Maa 控制器触摸点击 | ✅ |
| `LongPress` | 触摸长按 | ✅ |
| `Swipe` | 触摸滑动 | ✅ |
| `Scroll`（滚轮） | `android_scroll`：按 target 做垂直 swipe | 🔧 |
| 相对鼠标移动（视角） | `look_relative`：Android 在 `(640,360)` 用触点 7 拖拽；桌面 `post_relative_move` | 🔧 |
| `Alt+Click` | Alt 忽略，普通点击 | ✅ |
| Win32 `SendInput`（PinkPawHeist core3） | 未移植，任务已关闭 | ⏸ |
| Win32 键盘轮询 | AutoFScroll / 数据集，任务关闭 | ⏸ |
| WASAPI loopback | SoundTrigger，任务关闭 | ⏸ |

### 6.1 输入分类：点按 / 相机 / 拖拽 / 长按

搬运 MouseMove / Click / Swipe / Scroll 前必须先判断意图，不能统一改成一种手势：

| 桌面输入 | 判断依据 | Android 替代 | 代码入口 |
|---|---|---|---|
| 绝对坐标 MouseMove、OCR 文字框、`Click` target、Alt+Click | 有明确 x/y 或识别框，下一步是点击 | 短按目标点 `(x,y)` | `click_rect`、`click_override`、`close_button_click`、`phone_menu_exit` |
| `post_relative_move(dx,dy)`、`RelativeMove`、视角/转向/看 | 只有 dx/dy，没有绝对目标 | 在 `(640,360)` 用触点 7 拖拽 | `look_relative`、`Movement.mouse_move` |
| `Swipe`、滑动条、地图拖动 | 明确 begin/end 或需要按住移动 | touch down → move → up | Maa `Swipe` / `post_swipe` |
| `Scroll`（滚轮） | 一维 dy，没有 begin/end | 在 target 上做竖直 swipe | `android_scroll` |
| `LongPress` / 按住 | 需要在同一点保持按下 | touch down → sleep(duration) → up | Maa `LongPress` / `post_touch_down` + 延迟 + `post_touch_up` |

规则：

- 点按不要走 `post_relative_move`，否则会被当成相机拖拽。
- 相机转向不要走 `click_rect`，否则只会点一下画面。
- `ClickKey` 只表示键盘按键，Android 端全部由 `TouchKeyMap` 转成点按/摇杆；它不表示相机移动。
- `KeyDown` + `KeyUp` 天然支持长按（`TouchKeyMap.tapUp` 保底 55ms）。

触点分配（避免手势互相打断）：

| 触点 | 用途 |
|---|---|
| 0 | 浮动摇杆（W/A/S/D、方向键） |
| 1-4 | 音游四条判定线（D/F/J/K） |
| 4 | 通用 UI 点按 `click_rect`（音游进行时不会执行 UI 点按） |
| 5/6 | 钓鱼二阶段左/右按钮 |
| 7 | 相机/视角拖拽 |
| 8-15 | `TouchKeyMap` 的键盘点按 |

## 7. 暂不搬运/关闭

`PinkPawHeist`、`FountainCheckin`、`Tetris`、`Volleyball` / `VolleyballWeekly` / `NewVolleyball`、`AutoPlay`、`BagelSpam`、`AutoFScroll`、`AutonomousDrivingDataset`、`OnlineMapNavigation`、`SoundDodge`。

## 8. 仍待处理

- 重新构建并安装包含上述 🔧 项的版本（v13 构建中）。
- 视角拖拽灵敏度需要实机校准（`look_relative` 当前 1:1 像素拖拽）。
- 失效撤离点的暗灰状态判断（OCR 文字相同，不能只靠文字）。
- PinkPawHeist 若要重新开放，需把 `pinkpaw_core3` 的 Win32 输入层换成控制器。
- 钓鱼 E/R 在实战中的位置/时机需要跟上游任务回归确认；Q 在钓鱼模式当前忽略。

## 9. 输入路径审计

运行：

```powershell
python android/scripts/audit_touch_inputs.py
python android/scripts/audit_touch_inputs.py --strict   # 有未映射键时返回 1
```

脚本会扫描 `assets/resource/base/pipeline/**/*.json`，报告：

- `ClickKey` / `LongPressKey` / `KeyDown` / `KeyUp` 的键码是否在 `TouchKeyMap` 有触摸替代；
- 仍残留的 `MouseMove` / `RelativeMove` / `Scroll` 鼠标动作；
- `Swipe` / `LongPress` / `TouchDown` / `TouchMove` / `TouchUp` 原生触摸动作数量；
- JSONC 解析失败的文件。

当前结论：

- Android 可用任务用到的键已覆盖：`F1~F5`、`B/C/J/M/T`、`Esc`、`Space`、`Shift`、`W/A/S/D`、方向键、`E/Q/R/G`、`F`、`1/2/3`、鼠标左/右键。
- `Delete`、`Ctrl/Alt`、`4` 在 Android 端显式消费，不注入键盘事件；依赖它们的任务已关闭。
- `Swipe` / `LongPress` 直接走 Maa 触摸，不需要转换。
- `Scroll` 统一由 `android_scroll` 转成竖直 swipe（扫描全部 pipeline，新增文件也会覆盖）。
- `SceneClickBlankToExit` 已从 Esc 改为 `scene_click_blank_to_exit`：Android 点空白 `(300,360)`，桌面仍按 Esc。
- 共享场景状态新增 OCR 兜底：`InBattlePassMenu`（环期赏令/历练奖赏）、`InScarboroughFairMenu`（斯卡布罗集市）；桌面模板仍然保留。
- 仍缺少触摸路径的只有已关闭任务：`Tetris`、`Volleyball*`、`PinkPawHeist`、`BagelSpam`、`AutoFScroll`、`FountainCheckin`、`SoundDodge`、`OnlineMapNavigation`。重新开放前必须先补触摸/OCR 层。
