# 纽博格林北环 · Unity 地形与赛道浏览器

**用 Unity 打开**　下载或克隆仓库，在 Unity Hub 中添加 `Project` 文件夹，使用 Unity 2022.3.62f2 打开 `Assets/Nordschleife.unity`，点击 ▶ Play。工程包含已生成的场景资源，无需先下载原始测绘数据。

**直接体验 Windows 版**　从 [Releases](https://github.com/linyinan11111-dotcom/Nordschleife-Unity/releases/latest) 下载 `Nordschleife-Demo.zip`，完整解压后双击 **Demo/Nordschleife.exe**。在全圈地图点选赛道后按 **3**，或按 **K** 直达 Karussell 再按空格。运行时全部数据来自本地。Windows 64 位版使用 Direct3D 11。移动演示程序时保留同目录下的 DLL 和数据文件夹。

| 北环全景 | Karussell |
| --- | --- |
| [![北环全景](Checks/thumb0.png)](Checks/view0.png) | [![Karussell](Checks/thumb1.png)](Checks/view1.png) |

| 操作 | 功能 |
| --- | --- |
| 1 | 自由观察。右键拖动转向，WASD 移动，Q/E 降低或升高，左 Shift 加速 |
| 2 | 北向上全圈俯视。点击路线附近选取里程 |
| 3 | 沿赛道飞行。滚轮调整高度，左右键快退或快进，界面上的 − / + 调速 |
| K、空格 | 定位并暂停在 Karussell，空格切换播放状态 |
| 拖动底部高程图 | 按三维里程定位。左下显示路段、里程、路面绝对高程、全宽横坡角 |
| 左侧图层 | 地形与正射、路面、建筑、树木、护栏、LPG、LPO、路线、弯道名分别开关 |
| H、Esc | 隐藏或恢复界面、退出程序 |

建议在近景开启 LPG 和 LPO 并关闭树木，用点云核对模型。俯视默认使用正射显示植被。透视相机在约 1.3 公里以内绘制实例树。演示包含路面碰撞网格，提供观察与飞行，不包含车辆操控。

## 工程与资料

Unity Hub 添加 **Project** 目录，使用 Unity 2022.3.62f2 和 URP 14.0.12，打开 **Assets/Nordschleife.unity** 后进入播放模式。工程内已保存 Terrain、模型和材质。无需 Cesium ion、付费插件或在线底图。

- **Bake/Road.gltf** 与同目录的 **Road.bin**、**Road.jpg** 共同构成全圈路面。glTF 用右手坐标，Z 指南。Unity 导入脚本从同一缓冲区读取并转换 Z、绕序和纹理坐标。
- **Bake/Center.csv** 每行约一米。字段依次为 Unity X、Y、Z、三维里程、横坡角、宽度、桥梁及其过渡区标记、OSM way ID 和通过筛选的点数。里程从 T13 路段开头计，横坡正值表示右侧高。
- **Bake/World.json** 记录原点、弯道、点数和拟合结果。**Checks/Pilot** 保存 285 米 Karussell 试段和横断面。**Checks/Karussell-alignment.png** 的黄线是中心线，青线是按 OSM 宽度推算的边界。
- **Bake/LPG-RGB.laz** 和 **Bake/LPO-RGB.laz** 为场景使用的着色抽样，分别有 991,170、1,093,047 点，保留 EPSG:25832 投影与绝对高程。原始合并 LAZ 位于 **Data**。抽样保留较多赛道走廊点，未保留全部激光属性。
- **Checks/view0.png** 至 **view3.png** 是 Windows 程序离屏渲染的全圈、飞行、自由观察和点云对照画面，不含界面。**Checks/geometry.json** 和 **Checks/Run.log** 保存检验结果。

## 空间基准

以 ETRS89 / UTM 32N 投影和 DHHN2016 高程为基准。X = E − 351600，Z = N − 5577700，Y = H − 296.93，单位米。矩形范围 7000 × 5700 米，四侧距路线边界约 428 至 456 米。地形最高点 714.53 米，垂直范围 417.60 米。

地形分 7 × 6 块，每块 1000 × 950 米。**Bake/T列_行.raw** 为 1025 × 1025、小端无符号 16 位，首行从西南角往东，行号向北增加。导入脚本直接写入 TerrainData。每块 JPG 为北向上 5000 × 4750，按正射世界文件裁切。运行版地形贴图压缩至每块 2048 × 2048，路面从原始 DOP20 单独采样。原始 JPG 仍在 Bake。

## 核验与限制

- OSM 关系 38566 第 60 版包含 53 段单向道路，均有宽度。按节点首尾相接，从 T13 闭合。平面重采样约 20.788 公里，三维网格中心线 20,825.69 米，比 20,832 米短 6.31 米。没有按目标里程拉伸。
- 路面中心高程 334.80 至 627.73 米，高差 292.93 米。全场地形高差包含附近山坡。两者不能互换。
- 采用约 1 米间隔、每个断面 17 个横向顶点。用 3,176,036 个回波进行分箱中位数和沿程平滑。20,788 个断面中 20,779 个有直接回波，其余使用邻近断面和 DGM1。五段桥梁结合桥面地物回波及两端趋势估计，桥下保留地形。Karussell 取起始约 140 米统计，全宽横坡峰值约 9.83°，局部峰值约 19.35°。
- 71 条 Terrain 接边的高度样本完全一致。离线检查 1,372,008 个路面位置，穿地计数为零。非桥梁边缘间隙 99 分位约 8.4 厘米，最大约 19.6 厘米，沿两侧做了 32 厘米下沿遮挡。Unity 运行测试 353,668 个路面顶点，最小间隙约 2.1 厘米。测试覆盖三个相机模式、点云渲染和飞行跨圈，未逐个手动测试界面按钮。
- 4,355 个 LoD2 建筑对象取自 CityGML。188,687 株简化树木由冠层局部高点估算，护栏由沿线连续低矮回波估算。树木、护栏可能有漏检或误检。2023 年正射与 2025 年 DGM1 存在时相差异，阴影、车辆、局部边线偏差及近景纹理模糊可能可见。此成果用于场景浏览与几何核对。

## 重建

仅在需要从原始数据重新生成场景时执行。仓库省略了原始测绘分块、Terrain 的中间 RAW 和 JPG、Unity 缓存及运行日志。重建会生成这些文件并更新场景和演示程序，请先关闭对应 Unity 工程。

在工作区根目录运行，使用 Python 3.13。下载器按 GeoShop 的县级 Metalink 清单选择 56 块 DGM1、20 块 DOP20 及其世界文件、56 块合并 LAZ 和 20 块 LoD2，校验大小及 SHA-256。原始文件约 24.6 GB。

```powershell
python -m pip install -r Tools/requirements.txt
.\Tools\rebuild.ps1
```

原始数据齐全时可加 `-Offline`。完成重建后，重新校验可用 `python Tools/verify.py`，从完整导出数据重新组装和实测可用 `.\Tools\assemble.ps1 -Ready -Test`。编辑器路径在 Tools/assemble.ps1 中。原始数据版本改变时需在新的工作副本重新生成 Cache、Bake 及 Project/Assets/Survey，防止复用旧缓存。

## 署名

©GeoBasis-DE / LVermGeoRP · [GeoShop RLP](https://geoshop.rlp.de/) 提供 DGM1、DOP20 RGB、LPG/LPO 及 LoD2。已裁切、重采样、着色、拟合和转换，具体文件及来源见 Data/sources.json。

© OpenStreetMap contributors · [北环关系 38566](https://www.openstreetmap.org/relation/38566) · [OpenStreetMap 版权与 ODbL 条款](https://www.openstreetmap.org/copyright)。路线、名称和路宽来自 OpenStreetMap。
