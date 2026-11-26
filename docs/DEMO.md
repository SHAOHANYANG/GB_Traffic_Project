# STATS19 项目演示顺序

## 新版交付与演示（2026-11-25）

无需启动服务时，下载并用 Chrome 打开 `outputs/GB_STATS19_Dashboard.html`。它包含数据与绘图库，日期、地区、网格钻取和导出均在本地执行。下列六页对应提案：

1. **Recent trend**：全国总数为 202,452；选择 `E09000033`，日期 `2025-01-01` 到 `2025-03-31`，应显示 235。说明日期首尾都包含在内。
2. **Hotspots**：检查浓度图、Top 10 和网格月度趋势。切换地区后榜单和趋势一起变化。年度比较固定为 2024 对 2025，包含小样本与月份覆盖状态。
3. **Conditions and users**：切换天气、照明、路面；检查类别计数、严重度分母与区间。查看伤亡者和车辆，解释人员、车辆、事故是不同单位；下载 CSV。
4. **Historical comparisons**：展示 1979—2025 历史；分别选城乡、道路类型以及 `legacy:` 地区。该面板使用全部历史年份，不能把早期代码当成当前边界。
5. **Statistics**：展示筛选范围内的占比与 Wilson 区间；再展示固定两年的月份调整变化。农村原始同比增加不等于统计已确认显著上升。
6. **Forecast evaluation**：2021—2023 固定候选，2024 选模，2025 测试；所选 12 月均值 MAE 0.698，Top 10 重合率 39.17%。2026-01 推算未验证，不能介绍为今天的实时预测。

下载一份筛选结果，核对筛选元数据、快照和画面计数。离线空间图使用经纬度坐标；在线底图需启动 Streamlit 并允许加载地图瓦片。代码层面的 AppTest/JavaScript 检查已完成，当前会话未完成真实浏览器视觉验收。

最后展示 `outputs/course_cluster/cluster_validation.json` 和 `layout_benchmark/runs.csv`：完整 1.53 GB 主表已在 HDFS/Spark/Hive 验证，四种布局性能实验保留真实查询记录。`docs/PROPOSAL_AUDIT.md` 记录所有目标证据及联网更新、计划任务和远端发布的待办。

解压后，在 `GB_Traffic_Project` 目录启动仪表盘。若当前 Python 已安装 `requirements-local.txt` 中的依赖，运行 `python -m streamlit run app.py`。本机已安装依赖的环境可运行以下命令。

```powershell
& 'D:\anaconda\python.exe' -m streamlit run app.py
```

1. 打开全国总览，说明 STATS19 的 1979–2025 完整数据与 2024–2025 近期展示范围。展示近两年 **202,452 起**、有有效坐标 **202,450 起**，解释为什么历史无坐标记录仍计入全国统计。
2. 切换至一个地方行政区和跨月日期范围。对照趋势、伤亡指标、星期与小时和 CSV 导出，再选一个网格展示月度变化。回到全国比较城乡同月，农村事故数增 **2.24%**，城市下降 **0.23%**。这些是记录事故数，缺少行程暴露量分母。
3. 展示 2025 回测，说明模型在 2024 验证集选定。过去 12 个月均值的 MAE 是 **0.698 起/网格/月**，实际 Top 10 平均重合率是 **39.2%**。打开分组结果，说明低频网格下零预测的 MAE 更低。2026 年 1 月属于等待最终发布记录验证的预测。
4. 用 `outputs/course_cluster/cluster_validation.json` 与 `outputs/course_cluster/benchmarks/` 说明全量 HDFS/PySpark/Hive 核对和 Spark 的实际计时。区分原始文件大小、清洗 CSV 和月度分区 Parquet 的比较口径。

彩排时选择地方行政区代码 `E09000033`，日期设为 2025-01-01 至 2025-03-31。应显示 **235 起碰撞**，其中 **235 起有可用坐标**。在 Hotspots 页关闭侧栏的 **Use online basemap**，即可用经纬度散点图继续展示。排名、趋势和 CSV 导出使用同一组筛选结果。

静态备份为 `outputs/figures/gb_annual_collisions.png` 和 `outputs/tables/hotspot_top10.csv`。演示日期、时长和必交材料以 Brightspace 发布的期末要求为准。
