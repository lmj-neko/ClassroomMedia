# ClassroomMedia 部署说明

教室多媒体值守系统：作息长条显示、上下课播报、值日轮转、Web 管理台。

## 一、本地开发运行

```bash
pip install -r requirements.txt   # flask edge-tts(7.3.1) qrcode pillow
python main.py
```

- 桌面长条自动显示，右上角无入口；双击程序图标/再次运行可打开设置窗口。
- 管理台：本机浏览器 http://127.0.0.1:8000/login ，手机同网段扫码即开。
- 运行期数据在 `data\`（打包后自动切到 `%APPDATA%\ClassroomMedia`）。

## 二、打包

```bash
build.bat            # 或 pyinstaller ClassroomMedia.spec
# 产物 dist\ClassroomMedia\ClassroomMedia.exe
```

制作安装包（把 dist 产物嵌入 Setup）：

```bash
pyinstaller install.py --onefile --windowed ^
  --add-data "dist\ClassroomMedia;payload" --name Setup
```

## 三、装机（教室机）

1. 双击 `Setup.exe` → 立即安装（复制程序到 `%LOCALAPPDATA%\ClassroomMedia`、
   写 HKCU 开机自启、建快捷方式、初始化数据、登记卸载信息，全程无需管理员）。
2. 卸载：控制面板 →「教室多媒体值守」，或运行 `uninstall.py`。

## 四、机房禁用 exe 的备选（embeddable 便携包）

1. 下载 Python 3.11 embeddable zip 解压到 `PortableRuntime\`；
2. 开发机执行 `pip install --target=./PortableRuntime/lib flask edge-tts qrcode pillow`；
3. 编辑 `PortableRuntime\python311._pth`，加入 `lib` 和 `..` 两行；
4. 把整个文件夹拷到目标机，双击 `run.bat` 即运行（本机无需装 Python）。

## 五、默认密钥

- 动态密钥：登录页出题（汉明距离 k → 斐波那契第 k+c 项 + (d/2)²），5 分钟轮换、错 3 次换题。
- 普通密钥：`config.json` 的 `admin_key`，出厂默认 `class2026`，装机后请立即在设置中修改。

## 六、模块速览

| 文件 | 职责 |
|---|---|
| main.py | Tk 主线程 + Flask 守护线程入口，单实例互斥 |
| core/paths.py | 打包资源路径（_MEIPASS）/数据路径适配 |
| core/tts.py | edge-tts 独立事件循环线程，非阻塞播报 |
| gui/app.py | 状态机：长条切换/课间/值日/通知播报时序 |
| web/app.py | 登录二维码、课表/值日/通知 API，上课时强通知 403 |
| install.py | HKCU 自启 + 快捷方式 + 卸载登记 |
"# ClassroomMedia" 
