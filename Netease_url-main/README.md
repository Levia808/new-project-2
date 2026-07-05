# 缃戞槗浜戦煶涔愬伐鍏风

## 当前会员登录方式

本项目兼容上游 `Suxiaoqinx/Netease_url` 的文档方式：登录网易云音乐网页版后，在浏览器开发者工具 Network 中复制请求头里的 `Cookie`，写入项目根目录 `cookie.txt`。当 `runtime/config/cookie.txt` 没有真实 `MUSIC_U` 时，程序会自动读取根目录 `cookie.txt`；如果该 Cookie 是测试占位值或不包含 `MUSIC_U`，会员音质解析会被明确拒绝，不会把降级结果当作高音质成功。二维码登录仍可用，但不是当前阶段的唯一入口。

## 目标站点兼容接口

本地服务已补齐 `wyapi.toubiec.cn` 前端会调用的主要业务接口别名：`/api/search`、`/api/getSongInfo`、`/api/getSongLyric`、`/api/getSongUrl`、`/api/getMusicUrl`、`/api/getAlbum`、`/api/playlist_trackall`、`/api/user/playlist`、`/api/userPlaylist`、`/api/toplist`、`/api/getcomments`、`/api/song/wiki`。同时兼容常见网易云生态路径：`/cloudsearch`、`/search/get`、`/song/url/v1`、`/song/detail`、`/lyric/new`、`/playlist/detail`、`/playlist/track/all`、`/album/detail`、`/album/songs`、`/artist/top/song`、`/artists`、`/login/status`、`/login/qr/create`、`/login/qr/check`。这些接口会同时返回本项目原有的 `success/status/data` 字段和目标站点风格的 `code/result` 字段，便于前端迁移。

涓€涓熀浜?Flask 鐨勭綉鏄撲簯闊充箰瑙ｆ瀽宸ュ叿锛屾彁渚?Web 鐣岄潰鍜?REST API锛屾敮鎸佹瓕鏇叉悳绱€佸崟鏇茶В鏋愩€佹瓕鍗曡В鏋愩€佷笓杈戣В鏋愬拰闊充箰涓嬭浇銆?
> 浠呯敤浜庡涔犲拰涓汉鐮旂┒銆傝閬靛畧缃戞槗浜戦煶涔愭湇鍔℃潯娆俱€佺増鏉冭鍒欏拰褰撳湴娉曞緥娉曡銆?
## 鍔熻兘

- 姝屾洸鎼滅储锛氭寜鍏抽敭璇嶆悳绱㈡瓕鏇层€?- 鍗曟洸瑙ｆ瀽锛氭寜姝屾洸 ID 鎴栭摼鎺ヨ幏鍙栨瓕鏇蹭俊鎭€佹瓕璇嶅拰鎾斁鍦板潃銆?- 姝屽崟瑙ｆ瀽锛氳鍙栨瓕鍗曚俊鎭拰姝屾洸鍒楄〃銆?- 涓撹緫瑙ｆ瀽锛氳鍙栦笓杈戜俊鎭拰姝屾洸鍒楄〃銆?- 闊充箰涓嬭浇锛氭寜鎸囧畾闊宠川涓嬭浇闊抽鏂囦欢锛屽苟鍦ㄥ彲鐢ㄦ椂閫氳繃 ffmpeg 鍐欏叆鍏冩暟鎹€?
鏀寔闊宠川锛?
`standard`銆乣exhigh`銆乣lossless`銆乣hires`銆乣jyeffect`銆乣sky`銆乣jymaster`銆乣dolby`

楂橀煶璐ㄨ祫婧愰€氬父闇€瑕佹湁鏁堢殑缃戞槗浜戦煶涔愪細鍛樿处鍙枫€俉eb 椤甸潰鏀寔缃戞槗浜戦煶涔?App 鎵爜鐧诲綍锛岀櫥褰曟垚鍔熷悗浼氳嚜鍔ㄤ繚瀛樺埌 `runtime/config/cookie.txt` 骞剁洿鎺ョ敤浜庤В鏋愬拰涓嬭浇銆?
## 鐜瑕佹眰

- Python 3.10+
- pip
- 鍙€夛細ffmpeg锛岀敤浜庡啓鍏ラ煶棰戝厓鏁版嵁鍜屽皝闈?- Docker / Docker Compose锛屽彲閫?
## 鏈湴杩愯

鏈€绠€鍗曟柟寮忔槸鍙屽嚮椤圭洰鏍圭洰褰曠殑锛?
```text
start-web.bat
```

瀹冧細鑷姩鍒涘缓/澶嶇敤 `.venv`銆佸畨瑁呬緷璧栥€佸鍒?`.env`銆佸惎鍔?Flask 鏈嶅姟锛屽苟鎵撳紑鍓嶇椤甸潰銆?鍚姩鍚庝細淇濈暀涓€涓湇鍔＄獥鍙ｏ紱浣跨敤鏈熼棿淇濇寔璇ョ獥鍙ｆ墦寮€锛岄渶瑕佸仠姝㈡椂鍦ㄧ獥鍙ｄ腑鎸?`Ctrl+C`銆?
涔熷彲浠ヤ粠 PowerShell 涓€閿惎鍔細

```powershell
Set-Location "C:\Users\27418\Documents\New project 2\Netease_url-main"
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-local.ps1
```

濡傛灉 5000 绔彛琚棫鐗堟湰鏈嶅姟鍗犵敤锛?
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-local.ps1 -ForceRestart
```

鍋滄鏈嶅姟锛?
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\stop-local.ps1
```

濡傛灉浣跨敤榛樿鍙屽嚮鍏ュ彛锛岀洿鎺ュ湪鏈嶅姟绐楀彛鎸?`Ctrl+C` 涔熷彲浠ュ仠姝€?
鎵嬪姩杩愯鏂瑰紡锛?
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe main.py
```

## Electron 妗岄潰绔?
寮€鍙戣繍琛屾闈㈢锛?
```powershell
Set-Location "C:\Users\27418\Documents\New project 2\Netease_url-main"
.\start-electron.bat
```

`start-electron.bat` 浼氬鐢ㄧ幇鏈?Flask 鍚庣浠ｇ爜锛岀敱 Electron 涓昏繘绋嬪惎鍔ㄦ湰鍦?Python 鏈嶅姟锛岀劧鍚庢墦寮€妗岄潰绐楀彛銆?
鎵撳寘 Windows 渚挎惡鐗堬細

```powershell
.\build-electron.bat
```

鏋勫缓缁撴灉杈撳嚭鍒?`dist/`銆傛墦鍖呭墠寤鸿鍏堣繍琛屼竴娆?`start-web.bat` 鎴?`start-electron.bat`锛岀‘淇?`.venv` 鍜?Python 渚濊禆宸茬粡瀹夎瀹屾垚銆?
Windows 鎺у埗鍙板鏋滈亣鍒扮紪鐮侀棶棰橈紝鍙娇鐢細

```powershell
$env:PYTHONIOENCODING="utf-8"
.\.venv\Scripts\python.exe main.py
```

鍚姩鍚庤闂細

```text
http://127.0.0.1:5000
```

## 缃戞槗浜戜細鍛樿处鍙烽厤缃?
鎺ㄨ崘浣跨敤 Web 椤甸潰涓殑鈥滅綉鏄撲簯浼氬憳鈥濋〉闈細

1. 鍚姩鏈嶅姟骞舵墦寮€ `http://127.0.0.1:5000`銆?2. 杩涘叆鈥滅綉鏄撲簯浼氬憳鈥濄€?3. 鐐瑰嚮鈥滅敓鎴愮櫥褰曚簩缁寸爜鈥濄€?4. 浣跨敤缃戞槗浜戦煶涔愭墜鏈?App 鎵爜骞剁‘璁ょ櫥褰曘€?5. 椤甸潰鏄剧ず鈥滆В鏋愯处鍙峰凡灏辩华鈥濆悗锛岃璐﹀彿浼氱珛鍗崇敤浜庡崟鏇茶В鏋愩€佹悳绱€佹瓕鍗曘€佷笓杈戝拰涓嬭浇鎺ュ彛銆?6. 鐐瑰嚮鈥滈獙璇佽处鍙疯В鏋愨€濆彲浠ョ敤鎸囧畾姝屾洸鍜岄煶璐ㄧ‘璁ゅ綋鍓嶈处鍙锋槸鍚﹁兘瑙ｆ瀽鍑烘挱鏀?URL銆?
鐧诲綍鎴愬姛鍚庯紝鏈嶅姟浼氭妸璐﹀彿 Cookie 鍐欏叆 `runtime/config/cookie.txt`銆傚悗缁姹傞兘浼氬疄鏃惰鍙栬鏂囦欢锛屽洜姝や笉闇€瑕侀噸鍚湇鍔°€?
濡傛灉鎵爜鐧诲綍涓嶅彲鐢紝涔熷彲浠ユ墜鍔ㄥ湪 `runtime/config/cookie.txt` 涓～鍐欑綉鏄撲簯闊充箰缃戦〉鐗堣姹傚ご閲岀殑 Cookie锛屼緥濡傦細

```text
MUSIC_U=浣犵殑鍊? os=pc; appver=8.9.70;
```

鎵嬪姩鑾峰彇鏂瑰紡锛氱櫥褰曠綉鏄撲簯闊充箰缃戦〉鐗堬紝鎵撳紑娴忚鍣ㄥ紑鍙戣€呭伐鍏凤紝鍦?Network 涓换閫変竴涓姹傦紝澶嶅埗璇锋眰澶撮噷鐨?`Cookie`銆?
## 鐧诲綍鍜岃В鏋愯嚜妫€

濡傛灉椤甸潰鎻愮ず缃戠粶鍙楅檺锛屽厛鍦ㄩ槻鐏鎴栧畨鍏ㄨ蒋浠朵腑鏀捐褰撳墠铏氭嫙鐜 Python锛?
```text
.\.venv\Scripts\python.exe
```

Windows Defender 闃茬伀澧欏彲鍦ㄧ鐞嗗憳 PowerShell 涓繍琛岄」鐩彁渚涚殑杈呭姪鑴氭湰锛?
```powershell
Set-Location "C:\Users\27418\Documents\New project 2\Netease_url-main"
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\allow-python-outbound.ps1
```

濡傛灉绠＄悊鍛?PowerShell 褰撳墠鍋滃湪 `C:\Windows\system32`锛屼篃鍙互鐩存帴浣跨敤缁濆璺緞锛?
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\27418\Documents\New project 2\Netease_url-main\tools\allow-python-outbound.ps1"
```

鏀捐鍚庡彲浠ヨ繍琛屼竴閿嚜妫€锛岄獙璇佸綋鍓嶆満鍣ㄦ槸鍚﹀凡缁忚兘璁块棶缃戞槗浜戞帴鍙ｃ€佸綋鍓?Cookie 鏄惁鍙敤锛屼互鍙婃寚瀹氭瓕鏇叉槸鍚﹁兘瑙ｆ瀽鍑烘挱鏀?URL 骞朵笅杞斤細

```powershell
.\.venv\Scripts\python.exe tools\parse_self_check.py --level lossless --download --probe-account
```

需要从命令行完成扫码登录并验证解析、下载链路时：
```powershell
.\.venv\Scripts\python.exe tools\parse_self_check.py --qr-login --level lossless --download --probe-account
```

需要从命令行打开临时浏览器登录并验证解析、下载链路时：
```powershell
.\.venv\Scripts\python.exe tools\parse_self_check.py --browser-login --level lossless --download --probe-account
```

只需要自动扫码登录并写入当前解析 Cookie 时：
```powershell
npm.cmd run login:cookie
```

需要自动打开网易云网页登录页、完成登录后自动读取并写入 Cookie 时：
```powershell
npm.cmd run login:browser-cookie
```

需要临时浏览器登录后立刻验证会员音质解析和下载时：
```powershell
npm.cmd run login:browser-cookie:verify
```
该命令会先验证默认曲目；如果默认曲目被网易云降级，会自动扫描脚本中配置的候选曲目，并用第一个满足目标音质的候选继续下载验证。

已经登录后，只验证当前 Cookie 是否真实可用、无损解析是否未降级、下载是否成功时：
```powershell
npm.cmd run login:verify-current
```

需要扫码登录后立刻验证会员音质解析和下载时：
```powershell
npm.cmd run login:cookie -- --verify-parse --download --level lossless --song-id 33894312
```

如果已经从网易云网页登录态中手动复制了 Cookie，优先用 stdin、文件或环境变量写入，避免把 `MUSIC_U` 暴露在命令行历史和进程列表中：
```powershell
# 粘贴后按 Ctrl+Z 再回车结束输入
npm.cmd run login:cookie -- --cookie-stdin --verify-account

npm.cmd run login:cookie -- --cookie-file .\netease-cookie.txt --verify-account

$env:NETEASE_COOKIE="MUSIC_U=...; __csrf=..."
npm.cmd run login:cookie -- --verify-account
Remove-Item Env:\NETEASE_COOKIE
```

需要写入后立刻验证会员音质解析和下载时，加上 `--verify-parse --download`：
```powershell
npm.cmd run login:cookie -- --cookie-file .\netease-cookie.txt --verify-parse --download --level lossless --song-id 33894312
```

发布或最终验收时使用统一验收命令。已经先在桌面端“网易云会员”页面扫码登录时，可以直接复用 `runtime/config/cookie.txt` 中的真实登录态：
```powershell
.\.venv\Scripts\python.exe tools\v1_20260622_acceptance_check.py --song-id 33894312 --level lossless
```

也可以在同一次验收里生成二维码并等待扫码：
```powershell
npm.cmd run check:acceptance -- --qr-login --level lossless
```

或者在同一次验收里打开临时浏览器登录：
```powershell
npm.cmd run check:acceptance -- --browser-login --level lossless
```

验收报告会写入 `runtime/reports/`。只有当前 Cookie 不是测试占位值、网易云账号资料接口确认已登录、解析实际使用了 `MUSIC_U`、目标音质没有被网易云降级、下载成功、UI/播放器/打包/性能检查全部通过时，`summary.complete` 才会是 `true`。

需要进一步验证下载后的真实音频参数时，可使用音质审计工具：
```powershell
.\.venv\Scripts\python.exe tools\quality_audit.py 33894312 --levels lossless,exhigh --download --probe-account
```

如果默认验证歌曲被网易云降级，可批量扫描多个歌曲 ID，找出当前会员 Cookie 下真正满足无损的候选曲目：

```powershell
.\.venv\Scripts\python.exe tools\v2_20260622_lossless_candidate_scan.py 33894312 185668 --level lossless
```

桌面界面的“网易云会员”页也提供“无损候选扫描”，可直接输入多首歌曲 ID 或链接，查看哪些曲目满足目标音质、哪些被降级或不可解析；扫描会员音质前会默认确认网易云账号已登录。
## 閰嶇疆

澶嶅埗 `.env.example` 涓?`.env` 鍚庝慨鏀癸細

```text
HOST=0.0.0.0
PORT=5000
DEBUG=false
DOWNLOADS_DIR=downloads
MAX_FILE_SIZE=524288000
REQUEST_TIMEOUT=30
LOG_LEVEL=INFO
LOG_FILE=runtime/logs/music_api.log
LOG_MAX_BYTES=2097152
LOG_BACKUP_COUNT=3
CORS_ORIGINS=*
COOKIE_FILE=runtime/config/cookie.txt
```

- 绋嬪簭鍚姩鏃朵細鑷姩璇诲彇椤圭洰鏍圭洰褰曠殑 `.env`锛屾棤闇€棰濆瀹夎 `python-dotenv`銆?- 鎵爜鐧诲綍浣跨敤缃戞槗浜?Web 绔簩缁寸爜鎺ュ彛锛岀櫥褰曟垚鍔熷悗浼氭妸 `MUSIC_U` 鍐欏叆 `COOKIE_FILE`锛岄殢鍚庤В鏋愬拰涓嬭浇閮戒細澶嶇敤璇ヨ处鍙枫€?- `lossless`銆乣hires`銆乣sky`銆乣jyeffect`銆乣jymaster`銆乣dolby` 绛変細鍛橀煶璐ㄥ湪涓昏В鏋愬拰涓嬭浇鍏ュ彛閮戒細瑕佹眰鐪熷疄 `MUSIC_U`銆傛湭鐧诲綍鏃舵帴鍙ｄ細鐩存帴杩斿洖 `MEMBER_COOKIE_MISSING`锛屼笉浼氭妸缃戞槗浜戦檷绾у悗鐨勬櫘閫氶摼鎺ヤ吉瑁呮垚楂橀煶璐ㄨВ鏋愭垚鍔熴€?
璇存槑锛?
- `HOST` / `PORT`锛欶lask 鐩戝惉鍦板潃鍜岀鍙ｃ€?- `DOWNLOADS_DIR`锛氫笅杞芥枃浠朵繚瀛樼洰褰曘€?- `MAX_FILE_SIZE`锛氫笅杞芥枃浠跺ぇ灏忎笂闄愶紝鍗曚綅瀛楄妭锛涜缃负 `0` 琛ㄧず涓嶉檺鍒躲€?- `REQUEST_TIMEOUT`锛氬閮ㄨ姹傝秴鏃舵椂闂达紝鍗曚綅绉掋€?- `LOG_LEVEL`锛氭棩蹇楃骇鍒紝濡?`INFO`銆乣DEBUG`銆乣WARNING`銆?- `LOG_FILE`锛氭棩蹇楁枃浠惰矾寰勩€?- `LOG_MAX_BYTES`锛氬崟涓棩蹇楁枃浠跺ぇ灏忎笂闄愶紝榛樿 2MB銆?- `LOG_BACKUP_COUNT`锛氭棩蹇楄疆杞繚鐣欎唤鏁帮紝榛樿 3 浠姐€?- `CORS_ORIGINS`锛氬厑璁歌法鍩熸潵婧愩€?- `COOKIE_FILE`锛氬綋鍓嶈В鏋愯处鍙?Cookie 淇濆瓨璺緞锛涙湰鍦伴粯璁?`runtime/config/cookie.txt`锛孌ocker 榛樿 `/app/data/cookie.txt`銆?- 濡?`runtime/config/cookie.txt` 娌℃湁鐪熷疄 `MUSIC_U`锛屾闈㈤粯璁や細鍏煎璇诲彇涓婃父鏍圭洰褰?`cookie.txt`锛涗絾鏂扮殑鎵爜/涓存椂娴忚鍣ㄧ櫥褰曚細鍐欏叆 `COOKIE_FILE`/`runtime/config/cookie.txt`銆傛祴璇曞崰浣?Cookie 涓嶄細琚敤浜庝細鍛樿В鏋愩€?
## Docker 閮ㄧ讲

```bash
cp .env.example .env
docker compose up -d --build
```

鏌ョ湅鏃ュ織锛?
```bash
docker compose logs -f
```

鍋滄锛?
```bash
docker compose down
```

`docker-compose.yml` 浼氭寕杞斤細

- `data/` 鍒板鍣ㄥ唴 `/app/data`锛屾壂鐮佺櫥褰曟垚鍔熷悗瀹瑰櫒浼氳嚜鍔ㄥ垱寤哄苟鍐欏叆 `/app/data/cookie.txt`
- `runtime/downloads/` 涓烘湰鍦伴粯璁や笅杞界洰褰?- `runtime/logs/` 涓烘湰鍦伴粯璁ゆ棩蹇楃洰褰?
## API

鍩虹鍦板潃锛歚http://127.0.0.1:5000`

鎵€鏈?JSON 鍝嶅簲缁熶竴鍖呭惈锛?
```json
{
  "status": 200,
  "success": true,
  "message": "success",
  "data": {}
}
```

### 鍋ュ悍妫€鏌?
```http
GET /health
```

闇€瑕佽瘖鏂湰鏈烘槸鍚﹁兘璁块棶缃戞槗浜戞帴鍙ｆ椂锛屽彲浠ユ樉寮忓紑鍚閮ㄦ帰娴嬶細

```http
GET /health?check_external=1
```

鍝嶅簲閲岀殑 `external_api.reachable` 浼氭樉绀虹綉鏄撲簯鎺ュ彛鏄惁鍙闂紱榛樿鍋ュ悍妫€鏌ヤ笉浼氬彂璧峰閮ㄨ姹傘€?
鏇寸粏鐨勭綉缁滆繛閫氭€ц瘖鏂細

```http
GET /api/network-diagnostics
```

璇ユ帴鍙ｄ細妫€鏌ュ綋鍓?Python 杩涚▼鏄惁鑳借繛鎺?`music.163.com`銆乣interface3.music.163.com` 绛夌綉鏄撲簯鍩熷悕銆傝嫢杩斿洖 `network_blocked=true`锛岄€氬父鏄?Windows 闃茬伀澧欍€佸畨鍏ㄨ蒋浠舵垨娌欑绂佹 Python 鍑虹綉銆?鍓嶇鈥滅綉鏄撲簯浼氬憳鈥濋〉闈篃鎻愪緵鈥滄娴嬬綉鏄撲簯杩炴帴鈥濇寜閽紝浼氳皟鐢ㄥ悓涓€涓瘖鏂帴鍙ｃ€?
### 缃戞槗浜戜細鍛樻壂鐮佺櫥褰?
鐢熸垚鐧诲綍浜岀淮鐮侊細

```http
POST /api/qr-login/create
```

杩斿洖 `qr_image`銆乣qr_key` 鍜岃繃鏈熸椂闂淬€傚墠绔細浣跨敤 `qr_key` 杞鐧诲綍鐘舵€侊細
`qr_image` 鏄彲鐩存帴鏄剧ず鐨?data URL锛屽叾瀹為檯缂栫爜鍐呭涓?`qr_scan_url`銆俕qr_scan_url` 浼橀€堜娇鐢?`app_qr_url`锛堢綉鏄撲簯 App deep-link锛夛紝`qr_url` / `qr_text` 淇濈暀涓虹綉椤电櫥褰曞鐢ㄩ摼鎺ャ€? `qr_image_url` 是普通 PNG 图片接口路径，可作为 WebView 或浏览器不稳定渲染 data URL 时的兜底。

```http
POST /api/qr-login/status
Content-Type: application/json

{
  "qr_key": "浜岀淮鐮?key"
}
```

褰撹繑鍥?`login_status=success` 鏃讹紝鏈嶅姟宸茶嚜鍔ㄦ洿鏂?`runtime/config/cookie.txt`锛屽悗缁В鏋愬拰涓嬭浇浼氱洿鎺ヤ娇鐢ㄨ璐﹀彿銆?
鏌ョ湅鎴栦繚瀛樿处鍙峰娉細

```http
GET /api/member-cookie
POST /api/member-cookie
POST /api/member-cookie/browser-login
```

`POST /api/member-cookie`、`POST /api/member-cookie/browser-login`、`POST /api/qr-login/status` 和 `POST /api/qr-login/wait` 都支持登录后立刻验证会员解析能力。前端可在登录请求体里追加：

```json
{
  "verify_parse": true,
  "song_id": "33894312",
  "level": "lossless",
  "fallback_song_ids": "185668,33894312",
  "download": true
}
```

登录成功后响应会返回 `verification_status` 和 `verification`。如果主歌曲被网易云降级，服务会扫描 `fallback_song_ids`，并用第一个满足目标音质的候选曲完成下载验证；响应和验收报告不会暴露真实 Cookie 值。

楠岃瘉褰撳墠璐﹀彿鏄惁鑳借В鏋愭瓕鏇诧細

```http
POST /api/member-cookie/verify
Content-Type: application/json

{
  "song_id": "33894312",
  "level": "lossless"
}
```

该接口默认会先通过网易云账号资料接口确认 Cookie 已登录，再执行会员音质解析；仅排查解析分支时可临时传入 `"probe_account": false`。

### 鎼滅储姝屾洸

```http
POST /search
Content-Type: application/json

{
  "keyword": "鍛ㄦ澃浼?绋婚",
  "limit": 10
}
```

鍏煎瀛楁锛歚keywords`銆乣q`

### 鍗曟洸瑙ｆ瀽

```http
POST /song
Content-Type: application/json

{
  "url": "https://music.163.com/song?id=185668",
  "level": "lossless",
  "type": "json"
}
```

涔熷彲浠ヤ紶锛?
```json
{
  "id": "185668",
  "level": "lossless",
  "type": "url"
}
```

`type` 鏀寔锛歚url`銆乣name`銆乣lyric`銆乣json`

### 姝屽崟瑙ｆ瀽

```http
POST /playlist
Content-Type: application/json

{
  "id": "123456789"
}
```

### 当前账号歌单

```http
GET /api/user/playlist?limit=30&offset=0
```

未传 `uid` 时会读取当前 `runtime/config/cookie.txt` 中的真实 `MUSIC_U`，先获取当前网易云账号资料，再返回该账号歌单列表。也可以传 `uid` 或 `userId` 查看指定用户公开歌单：

```http
GET /api/user/playlist?uid=123456&limit=30
```

返回字段包含 `user`、`playlists`、`playlistCount`、`more`、`limit` 和 `offset`。桌面端“歌单”面板里的“我的歌单”按钮会调用该接口，点击列表项后复用 `/playlist` 打开歌单详情。

### 涓撹緫瑙ｆ瀽

```http
POST /album
Content-Type: application/json

{
  "id": "123456789"
}
```

### 涓嬭浇闊充箰

```http
POST /download
Content-Type: application/json

{
  "id": "185668",
  "quality": "lossless",
  "format": "json"
}
```

`format=file` 鏃剁洿鎺ヨ繑鍥為煶棰戞枃浠舵祦锛宍format=json` 鏃惰繑鍥炲凡涓嬭浇鏂囦欢淇℃伅銆?
## 甯歌闂

- 楂橀煶璐ㄨВ鏋愬け璐ワ細纭 `runtime/config/cookie.txt` 鏄湁鏁堜細鍛樿处鍙?Cookie锛屼笖姝屾洸鏈韩鏀寔璇ラ煶璐ㄣ€?- 绔彛鍗犵敤锛氫慨鏀?`.env` 涓殑 `PORT`銆?- 濡傛灉鎵爜鐧诲綍鎴栬В鏋愯繑鍥?`WinError 10013`锛岃鏄庡綋鍓?Windows/瀹夊叏杞欢/娌欑绂佹 Python 璁块棶澶栫綉 socket锛岄渶瑕佹斁琛?Python 鎴栨崲鍒板彲璁块棶澶栫綉鐨勭幆澧冦€?- 涓嬭浇娌℃湁鍏冩暟鎹細瀹夎 ffmpeg 骞剁‘淇濆懡浠よ鍙墽琛?`ffmpeg`銆?- Windows 杈撳嚭涔辩爜鎴栧惎鍔ㄥけ璐ワ細璁剧疆 `PYTHONIOENCODING=utf-8`銆?
## 璁稿彲璇?
MIT License銆傝瑙?`LICENSE`銆?
