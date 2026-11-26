# 数据与指标字典

## 主表与数据版本

分析单位为一次警方记录的人身伤害道路碰撞。完整原始主表按 `collision_index` 唯一标识。原始 CSV 不覆盖；`metadata/source_manifest.json` 保存文件名、来源、大小、行数和 SHA-256。

`snapshot_sha256` 指完整碰撞 CSV 的 SHA-256。补充文件与官方代码本的独立哈希保存在同一来源清单。所有分析表都需来自该清单对应的输入组合；碰撞哈希相同本身不证明补充文件从未修改。

| 字段 | 定义与处理 |
|---|---|
| `collision_id` | 去除首尾空白后的源 `collision_index`；无 ID 或日期无效的记录不进入日期分析；同一 ID 保留第一条有效源记录 |
| `collision_date` | 源 `date` 依 `%d/%m/%Y` 解析，且与源年份相符；无效日期保留在质量计数和排除说明中 |
| `year`、`month` | 从有效事故发生日期提取；不是下载日期或发布时间 |
| `weekday` | 从事故日期计算，星期一为 1，星期日为 7 |
| `hour` | 源时间必须符合 `HH:MM`，小时 00—23，分钟 00—59；否则为空 |
| `authority` | 合法 `[ESW]` 加八位数字的 ONS 代码优先；否则保留 `legacy:<district>`；无法识别为 `UNKNOWN`；未做边界统一重建 |
| `latitude`、`longitude` | 数值化原始坐标，不作位置插补 |
| `valid_geo` | 纬度在 49—61.5、经度在 -9—3；仅用于合理性筛选，不代表已经与英国国界多边形相交验证 |
| `severity` | 1=Fatal、2=Serious、3=Slight；其他值为空；这是事故最严重结果，非每名伤亡者的个体结果 |
| `ksi` | 事故严重度为 1 或 2 时为 1，为 3 时为 0；未知为空 |
| `adjusted_ksi` | 死亡事故取 1；2005 年起且源概率在 0—1 范围的严重/轻微事故采用 DfT 严重概率；不作跨记录插补 |
| `number_of_casualties`、`number_of_vehicles` | 非负整数；其他值为空；人数/车辆数不能直接当作事故数 |
| `*_label` | 官方工作簿 `2024_code_list` 的类别标签；缺失、无效与未映射值显式保留，不按零处理 |

## 汇总与分母

| 指标 | 单位、分母与排除 |
|---|---|
| `collision_count` | 有效日期且已去重的事故数；除地图外保留无坐标记录 |
| `fatal_count` | `severity == 1` 的事故数，不是死亡人数 |
| `severity_known` | 严重度为 1、2、3 的事故数 |
| `recorded_ksi` | 严重或死亡事故数 |
| `recorded_ksi_share` / `ksi_share` | `recorded_ksi / severity_known`；分母为零则缺失 |
| `ci_low`、`ci_high`（占比表） | 上述记录占比的 Wilson 95% 区间；描述性，不已自动解决空间相关或多重比较问题 |
| `adjusted_ksi_known` | 有可用调整值的事故数；历史汇总限 2005 年起 |
| `adjusted_ksi_sum` | 可用的调整严重概率之和，允许小数 |
| `adjusted_ksi_share` | 概率和除以可用调整值的事故数；需同时展示覆盖分母 |
| `casualty_count_known` | 有可用伤亡人数的事故数 |
| `casualties` | 可用伤亡人数之和；缺失人数贡献 0 仅为求和操作，须同时说明缺失事故数 |
| `valid_geo`（汇总列） | 有效坐标事故数；`collision_count - valid_geo` 为地图排除数 |

## 补充表

伤亡者与车辆表分别以多对一方式关联碰撞表。时间、地区、事故严重度继承自已匹配碰撞。

| 表/字段 | 定义 |
|---|---|
| `dashboard_casualty.parquet` | 2024—2025 年已匹配伤亡者；唯一键为碰撞 ID、车辆编号、伤亡者编号 |
| `dashboard_vehicle.parquet` | 2024—2025 年已匹配车辆；唯一键为碰撞 ID、车辆编号 |
| `records` | 当前类别下的人员条数或车辆条数，视表而定 |
| `distinct_collisions` | 涉及该类别的不同碰撞数；各类别之间可重叠 |
| `fatal_casualties` | 个体 `casualty_severity == 1` 的人数 |
| 车辆类别严重占比 | 先在每个车辆类别内按碰撞 ID 去重，再以严重度已知碰撞为分母 |

## 时间覆盖与热点

`monthly_coverage.csv` 连续列出完整历史的年月：`present_in_final_release` 为该月在冻结来源中有观察，`missing` 为不存在观察，`partial_last_month` 为截止日期未到月末。零事故与缺数据不是同一含义。无法仅靠这一字段证明某地区警方提交完整。

热点年度比较要求 2024、2025 共 24 个来源月份均存在。地方记录不足 24 个月时，`coverage_status` 为 `incomplete_authority_period`，不输出确定的涨跌推断；不能推断缺月必定等于零事故。

| 字段 | 定义 |
|---|---|
| `grid_lat`、`grid_lon` | 分别取 `floor(latitude / 0.01)`、`floor(longitude / 0.015)`，包括负经度的向下取整 |
| 网格中心 | `((grid_lat + 0.5) * 0.01, (grid_lon + 0.5) * 0.015)`；单元物理宽度随纬度变化 |
| `rank` | 当前范围按事故数降序，再按两个网格编号升序稳定打破并列 |
| `persistent_top10_both_years` | 同一范围内 2024、2025 均进入 Top 10，且有完整地区观察月份 |
| `direction`（热点） | 两年均至少 10 起且同比 >=20% 为 increasing、<=-20% 为 decreasing，其余 stable；不足计数或月份则使用对应状态 |
| `months_higher/lower/unchanged` | 对同一网格的同一日历月做年度比较；只有来源与地区观察月份条件满足才解释这些计数 |

## 变化统计与预测

趋势统计中的 `rate_ratio` 为 2025 相对 2024 的日均报告事故数比率，已控制日历月份；不是每位旅客的事故风险比。此表的 `ci_low/high` 是年份系数的对数尺度 Wald 区间，不是占比 Wilson 区间。`pearson_dispersion` 大于 1 时放大标准误；`q_value` 与 `q_value_by` 分别按 scope 内的 BH、BY 方法校正。不足 24 月或每年少于 100 起时不估计。

预测候选使用 2021—2023 年合计至少 12 起的网格；2024 选择方法，2025 测试。`lag1`、`lag12`、`last3`、`last12` 和 `casualties_last3` 均先后移再计算；`sin_month/cos_month` 只用目标月日历。

| 指标 | 定义 |
|---|---|
| `mae`、`rmse` | 候选网格的每月计数误差，单位为事故/格/月；汇总表为月份指标的均值 |
| `top10_overlap` | 预测 Top 10 与实际全国 Top 10 的网格重合比例；实际榜单可含候选集合外网格 |
| `top10_gb_geo_coverage` | 预测 Top 10 中实际事故数 / 全国当月可定位事故数 |
| `candidate_gb_geo_coverage` | 候选格中实际事故数 / 全国当月可定位事故数 |
| `forecast_data_cutoff` | 该次预测允许的最后事故发生日期 |
| `target_month`、`horizon_months` | 目标年月及提前月份数，本项目为 1 |
| `phase` | validation、test 或 projection；projection 没有观测真值 |

历史与预测页面明确各自的观察窗口。近期共享日期/地区筛选不用于重新训练固定回测。所有导出都保留快照标识；近期结果同时保留筛选范围。
