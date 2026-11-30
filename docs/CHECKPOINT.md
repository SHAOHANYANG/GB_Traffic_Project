# STATS19 项目执行记录

## 报告暂缓：2026-11-29（纽约时间）

- 用户明确项目尚未完成，报告先不提供。此前 Word/PDF 为草稿，不是最终提交版。
- 从当前共享分支移除 `report/` 下的 Word/PDF 与构建说明，并将 `report/` 加入忽略规则；本地文件保留，既有提交历史不改写。
- README 和协作指南改为邀请组员检查仪表盘、源码与分析。待项目及团队复核完成后再整理报告；给组员的回复不再提及已提供报告。

## GitHub 团队交付：2026-11-29（纽约时间）

- 目标仓库为 `https://github.com/SHAOHANYANG/GB_Traffic_Project`。核验时仓库已有 README 与协作指南，曾为公开；在上传完整项目前已改为私有，并通过 GitHub 回读确认 `PRIVATE`。
- 本地原有六次提交（截至 `f8e6743`）全部保留。提交 `11339b2` 纳入离线仪表盘、协作说明、最新审计与已有计划任务修正；合并提交 `5efb178` 保留远端 `8e2a9a8` 及其父提交，未强制覆盖远端历史。
- `git push --set-upstream origin main` 已成功，GitHub 分支由 `8e2a9a8` 前进至 `5efb178`。项目源码、来源清单、报告 Word/PDF、自包含仪表盘与协作文档均已进入仓库；原始数据与完整输出仍由 `.gitignore` 排除。
- 对实际上传的 `dashboard/GB_STATS19_Dashboard.html` 运行离线数据集成检查通过；8 项 Python 回归测试通过。两项检查不能替代浏览器现场验收。
- 原有六次提交的作者均保留为 `SHAOHANYANG`。报告生成源中的团队 NetID 为 `sy4782, jz7581, jb9202`；未编造其他组员的个人贡献。
- 两位组员的 GitHub 用户名尚未知，当前未发送协作邀请。已准备询问用户名的信息，取得准确账号后再邀请。
- 本次为私有仓库团队评审交付，不是向 Brightspace 提交；报告仍为评审草稿，直接 Word 导出 PDF 的既有未完成项不变。以下日期段落保留历史状态，以本节更新 GitHub 交付结论。

## 接续验收：2026-11-26（纽约时间）

- 已完整读取用户指定分享页中的对话，并核对用户附件：108 个文件均与接续前的本地项目一致。原检查点压缩包保持不变。
- 官方来源检查、六个来源文件的实际下载及完整流水线均已成功。发布目录为 `data/releases/20261127T000151133253Z/`；通过校验后已原子激活。目录名为 UTC，实际工作日期为纽约时间 11 月 26 日。
- 事故主表 SHA-256 未变，仍为 9,116,617 条有效记录。车辆文件哈希发生变化，但按 `collision_index` 与 `vehicle_reference` 对全部字段逐条核对，937,265 条记录无新增、删除或字段修订，差异仅为行顺序。证据为 `outputs/vehicle_revision.json`。
- 全国、地方月度表与原检查点逐字节一致。模型指标差异仅为浮点舍入；最大 MAE 差异约 1.08e-14，选中模型、Top 10 指标及报告结论不变。
- Windows 任务 `GB_STATS19_Release_Update` 已注册，使用正常用户权限、隐藏窗口及执行日志。实际手动触发任务后成功完成完整下载检查，`LastTaskResult=0`。下次运行：2026-11-29 09:00，纽约本地时间；只在该用户登录且电脑/网络可用时运行。日志为 `data/releases/scheduled_update.log`。
- Chrome 中实际检查六个 Streamlit 页面、在线 OpenStreetMap 底图、日期与地区联合筛选、热点网格切换及 CSV 下载。E09000033 在 2025-01-01 至 2025-03-31 显示 235 起事故；下载条件表合计也为 235，筛选字段及来源哈希一致。证据为 `outputs/browser_acceptance.json` 和 `outputs/browser_download_road_conditions.csv`。
- 8 项回归测试通过；全量候选包校验通过；更新后的单文件 HTML 内嵌数据与筛选校验通过。单文件 HTML 的浏览器打开受到 file 协议限制，未宣称该文件也完成了浏览器现场验收。
- `outputs/` 已同步通过验证的活动版本，课程集群证据保持原样；自包含仪表盘已重新导出。
- 直接 Word 导出 PDF 的多次测试均卡住，原 Word/PDF 报告未被覆盖。原报告中的环境受限描述属于 11 月 25 日版本；本节及运行验收 JSON 记录之后已完成的步骤。直接导出链和报告运行状态文字的更新仍待完成。
- GitHub 身份已核验可用，项目无远端；目标仓库及可见性待用户指定。未擅自创建公开仓库或向 Brightspace 提交。

本次运行证据：`outputs/operational_status.json`、`outputs/browser_acceptance.json`、`outputs/resume_validation_2026-11-26.json`。以下保留原执行记录。

## 提案完整性补全：2026-11-25（纽约时间）

当前验收结论以 [PROPOSAL_AUDIT.md](PROPOSAL_AUDIT.md) 为准。以下为本次实际完成内容；后文保留此前执行记录。

- 完整新入口 `src/pipeline.py` 已从原始文件在新目录实际跑通：9,116,625 原始记录、9,116,617 有效记录，564 全国年月、229,519 地区年月组。与旧结果对照一致。
- 天气、照明、路面、伤亡者、车辆详情与 CSV 导出已接入日期/地区共享筛选。伤亡者与车辆分别关联，记录数为 256,155 和 367,462。
- 严重程度 Wilson 区间和分母支持所选地区、星期、小时、道路类型；补上年份效应、月份固定效应和日数 offset 的 Poisson 趋势统计，使用过度离散修正、BH 和 BY 校正。
- 来源缺月阻止热点比较；地区月份不足标记完整性问题。新增近期日汇总九项指标、地图数、补充表键/关联和模型输出校验。
- 2024 选模、2025 测试的五项方法结果复现，714,240 条回测预测。最优验证方法仍为过去 12 月均值；2025 MAE 0.698185、Top 10 重合率 39.17%。
- 八项回归测试通过；Streamlit AppTest 六页、全国总量、E09000033 的 2025 年第一季度 235 起、条件与严重程度分母及下载控件检查通过。离线 JavaScript 的同范围筛选核对一致。
- 新版 `outputs/GB_STATS19_Dashboard.html` 为可筛选和下载的自包含交互文件。旧 `GB_STATS19_Dashboard_Preview.html` 是以前的固定预览，请优先用新版。
- 受控发布检查证明同一版本激活不改指针字节；错误源哈希、被篡改的严重度日汇总会拒绝发布并保留当前指针。
- 报告更新为六个内容部分，位于 `report/`，Word/PDF 共享同一内容源。当前 Word COM 不可用，PDF 通过独立排版生成，见 `report/build_notes.json`。
- 实际 DfT 来源检查因网络/DNS 权限失败，Windows 定时任务因 CIM 访问权限失败。没有宣称已成功安装或自动更新；没有完成 GitHub 远端发布或当前浏览器现场操作。

本次依据文件：`outputs/completion_validation.json`、`bundle_validation.json`、`dashboard_validation.json`、`pipeline.log`、`regression_tests.log`。重新执行关键检查可用 README 中的命令。

日期 2026-11-15（纽约时间）

| 顺序 | 工作 | 核验与后续 |
|---|---|---|
| 1 | 下载并核对此前获批的 PDF | 10 月 27 日提交的 PDF 标题是 *Great Britain Traffic Collision Analysis and Hotspot Forecasting*。11 月 4 日教师反馈确认获批。Brightspace 当前 Assignments 列表只显示项目提案入口，期末报告和 Demo 的具体日期待核实。 |
| 2 | 冻结官方来源 | `metadata/source_manifest.json` 记录完整事故、五年事故/车辆/伤亡、官方数据字典和调整说明。完整事故 CSV 长 1,534,937,928 字节，逐行验证了 9,116,625 条记录，原始文件保留。 |
| 3 | 运行全量清洗 | `outputs/data_quality.json` 核对出 9,116,617 条可用于按日期分析的记录，1979-01-01 至 2025-12-31。8 条缺日期记录列在 `outputs/collision_date_exclusions.csv`。缺坐标保留在非地图分析中。 |
| 4 | 输出全国、地方行政区、道路类型和网格表 | 564 个月。全国、行政区和道路类型的合计均核对至 9,116,617 条。独立 SQLite SQL 在全量 Parquet 上验证了 564 个月，差异为 0。 |
| 5 | 近期热点、道路条件、统计和补充表 | 2024–2025 共 202,452 起事故，其中 202,450 起有合用坐标。伤亡表关联 256,155 条，车辆表关联 367,462 条，两者均无未匹配记录。补充数据只用于近期口径。 |
| 6 | 基线与预测回测 | 2021–2023 年锁定 5,952 个候选网格，2024 年选定过去 12 个月平均值。2025 年测试 MAE 为 0.698 起/网格/月，实际 Top 10 平均重合率为 39.2%。2026 年 1 月外推尚未用最终数据验证。 |
| 7 | 仪表盘 | 已通过 Streamlit AppTest 全国总览与地方行政区的部分日期筛选。历史与预测范围分别显示。现场联网底图和演示仍待验收。 |
| 8 | 更新和数据发布 | `src/check_release.py` 记录最近检查。当前命令环境不能解析 DfT 下载域名，保留了通过浏览器获取的冻结版本。 |
| 9 | 课程集群校验和性能测试 | NYU Dataproc 的 HDFS 文件哈希与冻结快照一致。Spark 3.5.3 / YARN 应用 `application_1788279331828_8101` 完成全量清洗。Hive 验出 9,116,617 个唯一 ID。564 个年/月汇总及 14 个数据质量字段与独立本地结果逐项相同。Spark 性能应用 `application_1788279331828_8103` 成功，原始证据在 `outputs/course_cluster/`。 |
| 10 | 期末报告、演示和提交 | [结果速览与报告底稿](RESULTS_DRAFT.md) 记录实测结果。[演示顺序](DEMO.md) 供彩排使用。报告 Word/PDF 位于 `report/`。Brightspace 最终提交与演示规格待核实。 |

## 续做与复现记录

| 工作 | 已核验的结果 |
|---|---|
| 行政区月度 Hive 核对 | 229,519 个键、7 项统计均与本地表一致。原始 `hive_authority.tsv` 和 `cluster_validation.json` 在 `outputs/course_cluster/`。 |
| 地区和热点变化 | 全国、国别、城乡、行政区的 24 个月分别与全国月度总数核平。报告事故数农村同比增加 2.24%，城市下降 0.23%。网格比较附有同比上升、下降和持平的月数。 |
| 四组 Spark 性能实验 | `application_1788279331828_8108` 显示 `FINISHED / SUCCEEDED`。三种查询×四种布局×四轮含预热，共 48 次记录，每组输出均经结果一致性校验。原始计时和下载校验在 `outputs/course_cluster/layout_benchmark/`。 |
| 预测留档和仪表盘 | 714,240 条网格回测预测含实际值；已核对旧的总评指标与这次复跑一致。仪表盘增加地区对照、伤亡计数、小时与星期热力图及分组误差。已用 E09000033 的日期筛选和离线热点图验证导出。 |
| 本地全量复跑 | 在新目录从源文件重新核验清单、清洗、汇总、独立 SQL 核对、分析并回测。`outputs/local_reproduction.json` 记录核验项和环境。 |
| 数据版本切换 | 通过同版本重复激活、错误哈希拒绝和新增、修订、缺失 ID 的受控测试。新数据文件的实际网络下载、定时部署和公开服务接入仍待真实环境验收。 |

两个 YARN 应用均显示 `FINISHED / SUCCEEDED`。清洗的 Spark 客户端写出完整结果后未及时退出。确认应用成功后，终止了等待中的本项目客户端，并从 Hive 阶段续跑。没有重跑清洗或触碰其他课程表。第二个应用写出完整计时后，从已完成的结果目录取得证据包，并用服务器 SHA-256 校验下载内容。

Brightspace 核验链接：[提交历史](https://brightspace.nyu.edu/d2l/lms/dropbox/user/folders_history.d2l?db=1213781&grpid=0&isprv=0&bp=0&ou=625958) · [教师反馈](https://brightspace.nyu.edu/d2l/lms/dropbox/user/folder_user_view_feedback.d2l?db=1213781&grpid=0&isprv=0&bp=0&ou=625958)
