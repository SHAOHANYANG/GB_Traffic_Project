# Great Britain Traffic Collision Analysis and Hotspot Forecasting

## Team review - 29 November 2026

This repository contains the current working draft for the group project.
Please review the dashboard, source code and report before final submission.

The [team repository](https://github.com/SHAOHANYANG/GB_Traffic_Project) is private.
Invited collaborators can review and edit it after accepting their invitations.

### Open the dashboard without installing Python

1. Select **Code > Download ZIP**, then extract the ZIP.
2. Open [dashboard/GB_STATS19_Dashboard.html](dashboard/GB_STATS19_Dashboard.html)
   in a current desktop browser.
3. Try the date filters, place-name/code search, six analysis tabs and CSV exports.

The file is a self-contained snapshot. GitHub displays HTML source on its file
page; download it to run the dashboard. The recent analysis covers 2024-2025;
historical summaries cover 1979-2025.

### Review and edit

See [the collaboration guide](docs/COLLABORATION.md).
Send Shaohan your GitHub username for repository write access. After accepting
the invitation, you can edit and commit changes, or open a pull request.

The [Word report](report/GB_STATS19_Project_Report.docx) and
[PDF report](report/GB_STATS19_Project_Report.pdf) are current review drafts.
The PDF was rendered from the same report content with ReportLab; direct
Word-to-PDF export was not verified.

### Run the live Streamlit dashboard

Use Python 3.12 or 3.13 and install the dependencies:

```sh
python -m pip install -r requirements-local.txt
```

Raw source data and complete generated outputs are excluded from Git. To
download the official sources, build and validate an isolated release, and
activate it, run:

```sh
python src/update_release.py --project .
python -m streamlit run app.py
```

This downloads several GB of source data and requires enough disk space for
both source files and generated releases. Existing frozen outputs can also be
rebuilt with `src/pipeline.py`; see the retained implementation notes below.

After changing offline dashboard source, regenerate the shared snapshot:

```sh
python src/export_dashboard.py PATH_TO_VALIDATED_OUTPUTS dashboard/GB_STATS19_Dashboard.html
```

### Current results and remaining review

- 9,116,617 valid collision records; 1979-2025 historical coverage.
- 2024-2025 detailed analysis: 202,452 collisions and separate casualty/vehicle joins.
- Forecast methods were selected on 2024 and tested on 2025. The selected
  12-month mean has test MAE about 0.698 and mean monthly Top-10 overlap 39.2%.
- Spark/Hive full-data validation and four-layout benchmark scripts are included.
- The January 2026 projection in this snapshot has not yet been evaluated
  against newly released observations.
- Team review, final demo preparation and course submission are still open.

The latest implementation audit is [docs/PROPOSAL_AUDIT.md](docs/PROPOSAL_AUDIT.md).
Source URLs, schema and dates are recorded in `metadata/source_manifest.json`.
Earlier notes below are retained as historical context; dated acceptance records
in the audit and checkpoint supersede old environment limitations.

---

## Retained implementation notes


## 接续状态（2026-11-26）

官方来源实际下载、完整重建、活动版本切换以及 Windows 任务的真实执行均已成功。Chrome 已实际检查六页 Streamlit、在线底图、联合筛选、热点选择和 CSV 下载。下次每周更新为纽约时间 2026-11-29 周日 09:00；用户须处于登录状态，电脑与网络须可用。

最新证据见 [接续记录](docs/CHECKPOINT.md) 与 `outputs/operational_status.json`。原报告保留 11 月 25 日版本：直接 Word 导出 PDF 仍卡住，运行状态文字尚未更新。GitHub 已确认登录，目标仓库待指定。下文的旧环境限制以本段及最新验收记录为准。

## 提案验收与交付（2026-11-25 更新）

先读 [提案逐项验收](docs/PROPOSAL_AUDIT.md) 和 [数据与指标字典](docs/DATA_DICTIONARY.md)。六页仪表盘、全量处理、统计与预测已提供；真实联网更新、Windows 计划任务安装和最终现场演示的环境限制在验收表中单列。

- 直接查看：在浏览器打开 `outputs/GB_STATS19_Dashboard.html`，无需启动服务；包含日期与地区筛选、网格钻取、历史比较、条件、道路使用者、统计、预测及 CSV 导出。
- 本地 Streamlit：双击 `start_dashboard.cmd`；默认使用现有 Anaconda，找不到时使用 PATH 中的 Python。
- 英文报告：`report/GB_STATS19_Project_Report.docx` 和同名 PDF，共六个内容部分。PDF 使用与 Word 相同的内容独立排版生成；Word COM 导出在当前环境不可用。

### 从原始文件完整重建并发布

先将来源清单中的官方文件准备在 `data/raw/`。新输出目录必须不存在；重跑时换一个目录名。

```powershell
python -m pip install -r requirements-local.txt
python src/pipeline.py data/raw data/releases/manual_20261125/outputs
python src/release_snapshot.py activate data/releases/active.json data/releases/manual_20261125/outputs data/raw/dft-road-casualty-statistics-collision-1979-latest-published-year.csv
python src/export_dashboard.py data/releases/manual_20261125/outputs outputs/GB_STATS19_Dashboard.html
python -m streamlit run app.py
```

完整入口会执行来源建档、清洗、汇总、独立 SQL 校验、条件与道路使用者分析、地区比较、趋势统计、预测回测和发布包一致性校验。它不会直接覆盖当前结果。`activate` 在校验成功后原子切换指针；重启仪表盘后读取新版本。离线 HTML 是固定导出，需要在更新后重新导出。

### 来源更新与周期运行

```powershell
python src/update_release.py --check-only
python src/update_release.py
powershell -NoProfile -File install_update_task.ps1
```

也可双击 `update_release.cmd` 执行完整更新。计划任务默认为本机时间周日 09:00、当前用户登录会话、普通权限。安装脚本成功后应检查计划任务和一次实际执行结果；当前执行环境的 CIM 权限拒绝注册，因此不能宣称已经安装。

仅检查响应头不能证明内容未修改。完整更新会下载来源清单中的所有文件、计算哈希，必要时对比 ID 与修订、完整重建后发布。每次完整下载约需数 GB 以内的带宽和额外磁盘空间；日期目录保留候选快照。`data/releases/source_state.json` 分别记录最后检查、成功检查、成功下载、活动版本与最新事故日期。网络失败只记录错误，不切换活动结果。

来源中存在一个月不等于该月每个地区都完整上报。来源缺月和不完整末月会阻止相关比较/预测；地区观察月份不足则标记资料不足，不输出确定的变化判断。

### 验证和报告重建

```powershell
python -m unittest discover -s tests -v
python tests/check_dashboard.py
node tests/check_offline.cjs
python src/validate_bundle.py outputs
python -m pip install -r requirements-report.txt
python src/build_report.py outputs outputs/course_cluster report
```

报告字体为 Times New Roman，当前 PDF 排版入口使用 Windows 字体目录。分布式运行证据与最新本地验收汇总保存在 `outputs/course_cluster/` 和 `outputs/completion_validation.json`。原始数据和输出不进入 Git；完整检查点压缩包另含结果和报告，源码仓库首次克隆后需按清单准备数据并重建。

两项集成检查针对批准提案使用的冻结版本，需先重建或取得检查点中的结果；离线检查另外需要 Node.js。它们验证页面逻辑和数据一致性，不能替代浏览器视觉验收。

本目录依据 Brightspace 2026-10-27 提交的[获批提案](docs/approved_proposal_2026-10-27.pdf)实施。2026-11-04 的教师反馈确认修订版获批，并要求优先完成数据处理和分析。纽约方案属于此前的提案草稿。

当前结果见 [执行记录](docs/CHECKPOINT.md)、[报告 PDF](report/GB_STATS19_Project_Report.pdf) 和 [演示顺序](docs/DEMO.md)。

数据使用英国交通部 [DfT STATS19](https://www.gov.uk/government/statistical-data-sets/road-safety-open-data) 最终发布版本。范围为英格兰、苏格兰和威尔士的警方记录人身伤害道路事故。完整事故表覆盖 1979–2025 年。近期展示窗口为 2024-01-01 至 2025-12-31。模型以 2021–2025 年网格聚合为输入。车辆与伤亡关联分析使用同源五年文件中的 2024–2025 年记录。

## 本地运行

本机已有依赖和分析结果时，可双击 `start_dashboard.cmd` 启动仪表盘。启动窗口保持打开，浏览器访问 `http://127.0.0.1:8501`。在限制本机网络的助手执行环境中启动可能失败，此时直接从 Windows 桌面运行该文件。

在项目目录运行。已有原始文件时可从验证数据清单开始。源文件放在 `data/raw/`，保留 DfT 文件名。

Git 仓库保存代码、SQL、来源清单和项目文档。原始数据、处理数据和生成的 `outputs/` 由下面的命令重新建立。首次克隆后须先准备源文件并运行分析流程，再启动仪表盘。

```powershell
python -m pip install -r requirements-local.txt
python src/snapshot.py data/raw metadata/source_manifest.json
python src/local_prepare.py data/raw/dft-road-casualty-statistics-collision-1979-latest-published-year.csv data/processed/full_snapshot_local outputs/data_quality.json --manifest metadata/source_manifest.json
python src/summarize.py data/processed/full_snapshot_local outputs/data_quality.json outputs/tables --compact-to data/processed/complete_parquet
python src/validate_local.py data/processed/complete_parquet outputs/tables outputs/local_validation.json
python src/analysis.py data/processed/complete_parquet data/raw outputs/tables outputs/figures
python src/regional_trends.py outputs/tables
python src/trend_statistics.py outputs/tables
python src/forecast.py outputs/tables outputs/models
python src/validate_bundle.py outputs
python -m streamlit run app.py
```

清洗输出必须使用新的目录。重跑时替换命令中的版本路径。建议在同一阶段保留 `data_quality.json`、`source_manifest.json` 和表内同一 SHA-256。

## 课程 Spark、HDFS 和 Hive

`run_cluster.sh` 在课程账号的个人目录启动全量运行，依次核验源文件、写入并重新校验 HDFS、提交 Spark、核对 Hive、执行 Spark 性能基准。把 `collisions.csv`、`run_cluster.sh`、`src/` 和 `sql/` 放在同一目录。将本地的 `outputs/data_quality.json`、`outputs/tables/national_month.csv` 和 `outputs/tables/authority_month.csv` 复制到该目录下的 `reference/`，用于独立比对。

```bash
bash run_cluster.sh
```

Hive 使用现有个人数据库中的独立外部表 `sy4782_nyu_edu.gb_stats19_7b80a3a8`。Beeline 输出分别和全国月度、行政区月度表核对。后者额外检查伤亡人数、可用伤亡记录数和致死事故数。性能脚本验证每次查询的输出值。默认比较未分区 CSV 与月度分区 Parquet。运行 `GB_STATS19_LAYOUT_MATRIX=1 bash run_cluster.sh` 加做四组对照，记录查询用时、写入时间、逻辑字节和文件数。

若 Spark 客户端在结果写完后迟迟不返回，先检查 YARN 最终状态、相应结果文件和 Parquet 的 `_SUCCESS`。仅在 YARN 确认成功时继续后续阶段，避免重写已完成的输出。

## 口径

- 地方行政区使用 DfT 报告的 ONS 代码。老记录没有 ONS 代码时保留 `legacy:` 编码。跨年度不能默认旧区与新区一致。
- `recorded_ksi` 表示已记录严重或致死的事故。占比分母是能判断严重程度的事故。调整值使用 2005 年起非致死事故的 DfT 严重概率，另加有记录的致死事故。仅在调整值覆盖明确的范围内解释结果。
- 没有有效经纬度的事故仍计入非空间分析。固定网格步长为纬度 0.01° 和经度 0.015°。实际宽度随纬度变化。区域筛选按事故记录的行政区进行，排名后以格子中心画图。
- 2024 与 2025 同期比较采用两年各至少 10 起事故、相对变化达到 20% 的描述性规则。两年均进各自范围 Top 10 的网格标记为持续热点。
- 地区比较对齐 2024 与 2025 的同一日历月。每年不足 100 起的地区标为样本不足。年度增减和至少三个同比季度同方向时，标记为较一致的变化。标签描述这两个年度的计数，无法排除长期趋势、行政边界变化和上报差异。国别由已报告的 ONS 行政区代码首字母识别，无法识别时保留 Unknown。
- 网格预测候选集合在 2021–2023 年锁定。2024 年选模，2025 年滚动测试，每个月同一组候选网格。Top 10 重合率对照大不列颠有坐标记录的实际热点，并报告候选范围覆盖率。
- `outputs/models/backtest_predictions.csv.gz` 保存五种方法的每个验证期、测试期网格预测和观测值。诊断表按开发期事故频次分组，也按各网格 2021–2023 年事故最多的国别分组。零预测用于检验稀疏网格的 MAE，对外推模型没有重新选模。
- DfT 采用周期发布，时间顺序回测基于冻结的最终快照。它模拟事故发生时间，未复现记录在现实中的发布时间。当前快照的最后完整月为 2025 年 12 月，故下一步外推为 2026 年 1 月。新快照进入时，预测目标随最后完整月前移，2024 选模与 2025 测试窗口保持可比。文件末月未结束时标记为部分观察并排除在模型训练外。

## 更新

`python src/check_release.py metadata/source_manifest.json outputs/release_checks.jsonl` 记录成功或失败时间、ETag 和文件长度，也可作为外部任务调度器的定期检查命令。文件大小相同只能作为信号。将新版本下载到单独的目录后，先运行 `python src/release_snapshot.py compare <旧事故CSV> <新事故CSV>`，核对新 ID、共同字段被修订的 ID、候选快照未出现的 ID 及字段变化。

在新的输出目录完成本地处理、验证、地区分析和预测后，运行 `python src/release_snapshot.py activate data/releases/active.json <新输出目录> <新事故CSV>`。成功后仪表盘自动读取该目录。哈希或指标校验失败时保留当前版本。旧输出目录可通过相同命令恢复使用。部署时可用 `GB_STATS19_RELEASE_POINTER` 指定独立的版本指针。
