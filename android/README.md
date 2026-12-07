# MaaNTE Android 绉绘

鏈洰褰曟妸妗岄潰鐗?MaaNTE 鎺ュ埌 **MaaFramework 鐨?Android 鍘熺敓杩愯鏃?*涓婏紝浜х墿鏄竴涓彲鐩存帴瀹夎鐨?APK锛屼笉闇€瑕佺數鑴戙€佹ā鎷熷櫒鎴?Termux銆?
## 鏋舵瀯

```
鈹屸攢鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹?鈹?MaaNTE Android APK                          鈹?鈹?                                            鈹?鈹? MaaFwApp (Kotlin/Compose, AGPL-3.0)         鈹?鈹?   鈹溾攢 PI 浠诲姟鐣岄潰 / 閰嶇疆 / 鏃ュ織              鈹?鈹?   鈹溾攢 Shizuku / Root 鐗规潈鏈嶅姟                鈹?鈹?   鈹斺攢 1280x720 铏氭嫙鍓睆 (VirtualDisplay)     鈹?鈹?                                            鈹?鈹? libMaaFramework.so  v5.16.1                鈹?鈹? libMaaAndroidNativeControlUnit.so          鈹?鈹?        鈫?AgentClient / AgentServer socket  鈹?鈹? CPython 3.13.15 + maafw 5.16.1             鈹?鈹?   鈹溾攢 agent/ (MaaNTE 鑷畾涔夊姩浣?             鈹?鈹?   鈹溾攢 OpenCV 4.11 / onnxruntime 1.31        鈹?鈹?   鈹斺攢 Pillow / requests / mido / ...        鈹?鈹斺攢鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹?```

- 瀹夸富鏉ヨ嚜 [MaaFwApp](https://github.com/Aliothmoon/MaaFwApp)锛屽凡瑁佸壀鎺?benchmark/testapp 绛変笌杩愯鏃犲叧鐨勬ā鍧椼€?- Python 杩愯鏃舵潵鑷?[MaaAgentCoreAndroid](https://github.com/Aliothmoon/MaaAgentCoreAndroid)锛圕Python 3.13.15 + `maafw` 5.16.1锛夈€?- MaaFramework 鍥哄畾涓?**v5.16.1**锛屼笌 MaaNTE 鐨?`requirements.txt` 鍜?Python binding 瀵归綈銆?- Android 鎺т欢鐢?MaaFwApp 鐨?`MaaAndroidNativeControlUnit` 瀹炵幇锛氭埅鍥?瑙︽帶/鎸夐敭閫氳繃 Shizuku锛堟垨 Root锛夋敞鍏ワ紝涓嶄緷璧栧閮?`adb` 杩涚▼銆?- 鍚庡彴妯″紡浼氬垱寤轰竴涓?**1280脳720 / 240dpi** 鐨勮櫄鎷熷壇灞忥紝绛変环浜庢闈㈡暀绋嬮噷鐢?ADB 鍒涘缓鐨勫壇灞忥紱娓告垙鍦ㄥ壇灞忎腑杩愯锛屼笉褰卞搷涓诲睆銆?- 鏂板浜嗕竴涓粎 Android 鍙鐨勩€屽惎鍔ㄦ父鎴忋€嶄换鍔★紝閫氳繃 `StartApp` 鍚姩 `com.hottagames.yh.laohu`锛涜繖鏄?MaaFwApp 鍚庡彴妯″紡鐨勫繀闇€鍏ュ彛銆?
## 鏋勫缓

鐜瑕佹眰锛?
- Windows 10/11銆丣DK 17銆丄ndroid SDK锛坧latform 37.0銆乥uild-tools 37.0.0锛?- NDK **28.2.13676358**銆丆Make **3.22.1**
- Python 3.10+锛堟瀯寤鸿剼鏈湰韬敤锛?
瀹夎 SDK 缁勪欢锛?
```powershell
sdkmanager "platforms;android-37.0" "build-tools;37.0.0" "ndk;28.2.13676358" "cmake;3.22.1"
```

浠庝粨搴撴牴鐩綍鎵ц锛?
```powershell
python android/build_android.py
```

棣栨鏋勫缓浼氳嚜鍔ㄤ笅杞藉苟缂撳瓨锛?
- MaaFramework Android aarch64 v5.16.1
- CPython agent core锛坅rm64-v8a锛?- OCR / 鍒嗙被 / 瀵艰埅妯″瀷
- OpenCV銆乷nnxruntime銆丳illow 鐨?Android arm64 wheel

浜х墿榛樿澶嶅埗鍒颁粨搴撳悓绾?`product/MaaNTE-Android-debug.apk`锛?
```text
MaaNTE-Android/
鈹溾攢 work/          # 鏈」鐩紙MaaNTE fork锛?鈹斺攢 product/
   鈹斺攢 MaaNTE-Android-debug.apk
```

甯哥敤鍙傛暟锛?
```powershell
python android/build_android.py --skip-download   # 澶嶇敤 android/.cache
python android/build_android.py --skip-agent      # 澶嶇敤 android/agent-dist
python android/build_android.py --skip-prepare    # 澶嶇敤 android/pi
python android/build_android.py --output-dir D:\out
```

鍙噸鏂版墦鍖?APK锛堟ā鍨嬨€丳ython runtime銆乶ative libs 閮藉凡灏辩华鏃讹級锛?
```powershell
cd android/host
.\gradlew.bat :app:assembleDebug
```

## 瀹夎涓庨娆′娇鐢?
1. 瀹夎 APK锛涘寘鍚?`org.maante.android`銆?2. 鎵撳紑 Shizuku锛岄€氳繃鏃犵嚎璋冭瘯鎴?Root 鍚姩鏈嶅姟锛涘湪 MaaNTE 鐨勩€屾潈闄愮鐞嗐€嶉噷鎺堟潈銆?3. 寤鸿鎶婃父鎴忓姞鍏ョ數姹犵櫧鍚嶅崟锛屽厑璁搁€氱煡鍜屽悗鍙拌繍琛屻€?4. 鍦ㄣ€屼换鍔°€嶉〉鐐广€屾坊鍔犱换鍔°€嶏紝鍕鹃€夈€屽惎鍔ㄦ父鎴忋€嶏紝纭娣诲姞鍚庣偣銆屽紑濮嬩换鍔°€嶃€?5. 棣栨杩愯浼氳В鍘?43 MB 璧勬簮鍜岀害 130 MB Python runtime锛岀◢绛夌墖鍒伙紱涔嬪悗鍚姩浼氬揩寰堝銆?
## 宸查獙璇?
- 璁惧锛歑iaomi 25091RP04C锛孉ndroid 17锛圓PI 37锛夛紝arm64-v8a
- APK 瀹夎銆丳I 瑙ｆ瀽銆佷换鍔″垎缁勩€?280脳720 铏氭嫙鍓睆鍒涘缓鍧囨甯?- Python runtime 鍐?`numpy 2.3.2`銆乣cv2 4.11.0`銆乣onnxruntime 1.31.0`銆乣Pillow 11.0.0`銆乣requests`銆乣mido`銆乣websockets` 瀵煎叆姝ｅ父
- `agent/main.py` 鍦?Android 涓婅烦杩?venv/pip锛岀洿鎺ヨ繛鎺?AgentServer

## Android 宸紓涓庨檺鍒?
| 鍔熻兘 | 鐘舵€?| 璇存槑 |
|---|---|---|
| 鏍稿績鏃ュ父/閽撻奔/鍜栧暋/瀹跺叿/棰嗗/淇勭綏鏂柟鍧?闊虫父/鎺掔悆绛夎Е鎽?OCR 浠诲姟 | 鉁?| 璧?MaaFramework Android 鎺у埗鍣?|
| 铏氭嫙鍓睆 / 鍚庡彴妯″紡 | 鉁?| MaaFwApp VirtualDisplay锛?280脳720@240dpi |
| 閿洏绫诲姩浣滐紙閽㈢惔銆佽Е鎽镐换鍔￠噷鐨?F/Esc锛?| 鉁?| 瀹夸富鎶?Windows VK 鏄犲皠涓?Android KeyEvent |
| 闊抽闂伩锛圫oundTrigger锛?| 鉂?| 渚濊禆 Windows WASAPI loopback锛坄soundcard`锛夛紝Android 涓嶆彁渚?|
| 缃戠粶鍧愭爣/鍦ㄧ嚎鍦板浘瀵艰埅 | 鉂?| 渚濊禆 `pktmon`/`pcap` 鎶撳寘锛孉ndroid 鏃犲搴旀潈闄愪笌鎺ュ彛 |
| AutoFScroll | 鉂?| 渚濊禆杞鐗╃悊 F 閿紝Android 娌℃湁鍏ㄥ眬閿洏鐘舵€?|
| 鏁版嵁闆嗛噰闆嗭紙鑷姩椹鹃┒锛?| 鉂?| 鍚屼笂锛屼緷璧栫墿鐞嗛敭鐩樿疆璇?|
| 鑷姩閽㈢惔 | 鈿狅笍 | 璧版帶鍒跺櫒鎸夐敭娉ㄥ叆锛岄渶娓告垙鎺ュ彈娉ㄥ叆鐨勯敭鐩樹簨浠讹紱涓嶅悓鏈哄瀷鍙兘琚郴缁熸嫤鎴?|
| 鏇存柊妫€鏌?| 鈿狅笍 | PI 鐨?MirrorChyan rid 鏄闈㈠寘锛孉ndroid 鍖呬細鎻愮ず鈥渞esource not found鈥濓紝涓嶅奖鍝嶄换鍔?|

鏈湪 Android 涓婂紑鏀剧殑浠诲姟浠嶄繚鐣欏湪椤圭洰閲岋紙鎺у埗鍣ㄥ垪琛ㄤ腑娌℃湁 `Android`锛屽洜姝や笉浼氬嚭鐜板湪 Android 浠诲姟椤碉級锛屾闈㈢増涓嶅彈褰卞搷銆?
## 婧愮爜鏀瑰姩璇存槑

- `android/host/`锛氳鍓悗鐨?MaaFwApp锛沗build-logic` 涓簲鐢ㄥ寘鍚嶆敼涓?`org.maante`锛屽苟鍔犲叆 `floatingx-compose` 渚濊禆銆?- `android/host/.../KeyCodeMapper.java`锛歐indows VK 鈫?Android KeyEvent 鏄犲皠锛屼緵 `ClickKey`/閽㈢惔浣跨敤銆?- `assets/interface.json`锛氭柊澧?`Adb` 绫诲瀷鐨?`Android` 鎺у埗鍣ㄣ€?- `assets/resource/tasks/*.json`锛氱粰鍙湪 Android 杩愯鐨勪换鍔¤拷鍔?`Android` 鎺у埗鍣ㄣ€?- `assets/resource/tasks/StartGame.json` + `base/pipeline/Common/StartGame.json`锛氬惎鍔ㄦ父鎴忎换鍔°€?- `agent/main.py`锛欰ndroid 璺宠繃 venv 鍜?pip锛岀洿鎺ヤ娇鐢ㄦ墦鍖呰繍琛屾椂銆?- `agent/custom/action/auto_piano/*`锛歐indows API 寤惰繜鍔犺浇锛汚ndroid 璧?Maa 鎺у埗鍣ㄣ€?- `agent/custom/action/SoundTrigger/SoundListener.py`锛氭闈㈤煶棰戜緷璧栧彉涓哄彲閫夈€?- `agent/custom/action/__init__.py`锛氬悇鍔ㄤ綔妯″潡鐙珛瀵煎叆锛屽崟涓闈笓灞炰緷璧栦笉浼氭嫋鍨叏閮ㄥ姩浣溿€?
鎵€鏈夊彲閲嶅搴旂敤鐨勬敼鍔ㄩ兘闆嗕腑鍦?`android/scripts/apply_port_patches.py`锛屼笂娓稿悓姝ュ悗閲嶆柊鎵ц鍗冲彲銆?
## 璁稿彲

- MaaNTE锛欰GPL-3.0-only
- MaaFwApp / MaaAgentCoreAndroid锛欰GPL-3.0
- MaaFramework锛歀GPL-3.0

鏈洰褰曚繚鐣?MaaFwApp 鐨?`LICENSE` 涓庝笂娓歌鏄庯紱鍒嗗彂 APK 鏃惰鍚屾椂閬靛畧涓婅堪璁稿彲璇併€
