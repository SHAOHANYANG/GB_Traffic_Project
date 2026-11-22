# STATS19 项目演示顺序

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
