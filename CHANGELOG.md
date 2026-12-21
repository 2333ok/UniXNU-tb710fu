# TB520FU 变更记录

## NativeMetal 主线候选 · port/nativemetal-mainline

基于 `v0.2-release02`，主线插件固定在 UniXNU/NativeMetal `db624fa1`，配套 limingerf/UniXNU-tb710fu `627d65fa` 的 18 个补丁和 `cf03f362` 的间接绘制依赖测试。包括 IOSurface 空几何恢复、A750 VSC 按需分配、AIR 参数编码及 FP16 修复。板级 GPU 内核驱动和显示配置沿用 RELEASE02。

### 并发转码与重启诊断 · 主机验证

- `d72c835` 将 selector 3 的 IOSurface 列表改为调用私有。两个客户端交错进入时，`ba3b802` 将第一路的编号 41 替换为空列表或第二路的编号 42。修复后两种交错均保留 41。
- `20c9b2d` 在读取 VPU 编码结果前同步 CAPTURE 缓存。`507d189` 避免提交映射不完整的画面和缺少格式描述的样本，先释放已完成帧的队列位置，再等待客端确认。排空期限随进度更新，交付失败通过 `ecfr` 返回。
- `ce812e5` 与 `8fe987a` 提供时间戳、解码画面与双客户端交错回归测试。历史样本中的 3 个缺帧和 2 个无输出任务均被识别。
- `d533ece` 增加独立的 `--panic-hold` 临时诊断构建，适用范围见 [BUILD.md](BUILD.md)。

两份临时镜像均从 `d72c835` 构建，各 66,555,904 字节，FAT 余量各 171,520 字节。配对诊断版与常规版的 UEFI、启动配置、插件、信任缓存、ADT 及 Data 载荷逐字节一致。两版均通过 Block ABI、内核解压回读和 FAT 校验，常规版通过 AVB 与 10 组启动模拟，配对诊断版通过 7 组临时启动模拟。尚未实机验证。

### WebKit 与 VideoToolbox · 主机验证

- `390ca5e` 启用 UniXNU 的只读系统扩展视图，打包时核对默认启动项的 GPU 参数及 DarwinBoot 长度。独立镜像 66,551,808 字节。
- `30ea633` 让同一 VideoToolbox 客户端的编码样本分片连续入队，发送完成后释放锁再等回复。入队失败时停止发送后续分片。主机回放 90 帧 H.264，其中 57 帧分片，共 148 条样本消息。并发回复未插入样本内部，重组后的编码数据逐字节一致。
- 含两项变更的镜像 66,555,904 字节，80 MiB FAT 余量 179,200 字节。两份镜像均通过插件签名与信任模块核对、Block ABI、内核解压回读、FAT、AVB 及各 10 组 BootShim 模拟。实机待验项目见 [KNOWN_ISSUES.md](KNOWN_ISSUES.md)。

### UBWC 与 Metal · 实机基线 `14203b6`

- 直接派发在管线特化前检查网格和线程组大小，非法参数写入命令缓冲区错误。按线程派发仅为不完整的末组设置尾组大小。
- A750 共享 BGRA8 渲染目标沿用上游布局选择。512×512 普通纹理在默认 UBWC 和线性布局下均通过上传与渲染读回。
- [原生程序](tests/tb520fu_metal.m)和[JavaScript 脚本](tests/tb520fu_metal.js)在候选上各通过六项，RELEASE02 各通过三项纹理测试。编译与 Data 卷更新行为见 [BUILD.md](BUILD.md)，实机验收范围见 [KNOWN_ISSUES.md](KNOWN_ISSUES.md)。
- 主机 PM4 ASan/UBSan 测试覆盖两种线程组规模、4,096 线程整组、4,097 线程尾组及非法维度。53 项 metal-plan 和 23 项 XNU 后端测试通过。
- Linux 离线全量构建 `14203b6` 生成 66,555,904 字节临时镜像。80 MiB FAT 余量 174,592 字节，插件签名检查、Block ABI、AVB 和 10 组 BootShim 模拟通过。
- 默认 UBWC 路径下完成 30 分钟混合压测，74,550 轮共 2,982,000 次计算派发和 2,385,600 次绘制，结果校验通过。WindowServer、Dock 和 Finder 的 PID 保持不变。测试期间 USB 供电，电量由 44% 降至 37%。

## RELEASE02 · 2026-12-21 · P0 第一批移植

基线为 RELEASE01（`c98e45fb`）和本地构建流程（`054c4734`）。构建命令及依赖见 [BUILD.md](BUILD.md)。

- UFS 使用原子忙槽计数，PRDT 直接写入传输描述符，保留 6 槽自适应等待阈值。导出的 ShengUfs 源码应用发布补丁，移除 `native_ufs_stats_text`。
- `native-ufs-root=1` 启用按需换入 I/O 提级。可用内存超过 8 GiB 时，空闲压缩延迟 180 秒启动，目标为可用内存的 70%，在压缩池达到一半时暂停补充压缩。活跃换入期间让出 CPU，保留常规 VM 回收。
- macOS 内核保留 DEVELOPMENT 引导参数，关闭 UBSan minimal runtime 和部分跟踪。仅为未指定活动模式的 locationd 设置 `OS_ACTIVITY_MODE=off`，规避同步状态采集与可达性回调间的死锁。
- A750 发布 AppleMetalOpenGLRenderer。仅在 TTBR0 切换时对 SMMU StateMismatch 最多重试 64 次，每次间隔 3 微秒。低温时减少 TSENS 读取，缩短 HFI 和 RPMh 初始等待，保留 12 档 OPP 和 E227 熄屏限频。
- ADSP 路由配置与其他设备共用 APPS SMMU 锁，缺少可共享的路由时选取空闲上下文，保留顶部 8 个 UFS bank。音频和蓝牙用户客户端启用默认锁，蓝牙增加管理员检查和接收长度限制。

### 主机验证

Linux 离线重编、arm64e 预链接、Block ABI、FAT、两张分离镜像 AVB 校验及 10 组 BootShim 模拟通过。UFS 主机测试、音频 798 项和蓝牙 326 项检查通过。

### 实机验证

TB520FU 通过 `fastboot boot` 临时启动，内核 UUID 为 `1C2E5496-4AB9-301D-BA57-00F9A664C0F1`。8 核在线，`hw.memsize=9558818816`，192 GiB APFS Data 以 `data-persist=2` 续接。

- UFS 四路并发各写 256 MiB，禁用文件缓存并同步落盘，重新打开后逐字节回验通过。
- 4,736 MiB 低可压缩内存全量回验通过。系统换出 181,049 页、换入 123,911 页，`vm.swapin_iotier_grants` 从 0 升至 7,745，压力等级从 2 恢复到 1。计数证明换入提级路径生效，未测量换入延迟改善幅度。
- 30 分钟连续观测共 31 次采样。每次经无线 SSH 写入并读回 32 MiB，连续绘制 16 帧到共享缓冲区纹理并抽检像素。各次均通过，WindowServer、Finder、Dock 进程保持不变。另完成 10 轮无线双向回传，每轮 10,824,928 字节，逐字节比对一致。
- 实机确认扬声器发声、触控拖动、键盘输入退格、触摸板滚动、菜单粘贴与 Win+V、按键熄屏和按键及双击唤醒正常。

沿用原有 HAL、信任缓存和 Wi-Fi 附件。普通纹理读回、Metal Compute、转码与 WCN7850 高负载限制见 [KNOWN_ISSUES.md](KNOWN_ISSUES.md)。分离镜像仅完成主机校验。
