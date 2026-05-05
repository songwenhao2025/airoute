# 静态路由规划（Static Route Planning）

物流网络静态路由规划工具，基于 `pandas` + `networkx` + `ortools` 实现节点联通性判断、最短路径计算、候选路径生成和 MILP 路由优化。

## 业务背景

针对分拨中心到分拨中心的干线网络，构建一套可落地、可迭代的路由规划能力：

1. 判断节点与节点之间是否可以联通
2. 计算可行路径和最短路径
3. 为每个 OD 生成若干候选路径
4. 基于候选路径做静态路由优化（MILP）
5. 逐步纳入物流业务约束：SLA、中转次数、线路容量、节点处理能力、固定开线成本、产品类型等

## 目录结构

```text
project/
├── data/                       # 示例输入数据
│   ├── nodes.csv               # 节点表
│   ├── edges.csv               # 边表（线路）
│   ├── od.csv                  # OD需求表
│   ├── products.csv            # 产品类型表
│   └── config.yaml             # 配置文件
├── src/                        # 源代码
│   ├── data_loader.py          # 数据加载（CSV/YAML）
│   ├── validators.py           # 数据校验
│   ├── graph_builder.py        # 图构建（networkx DiGraph）
│   ├── reachability.py         # 联通性判断、联通矩阵
│   ├── shortest_path.py        # 最短路径（跳数/时长/成本）
│   ├── candidate_paths.py      # K候选路径生成 + 约束过滤
│   ├── path_filters.py         # 路径过滤模块（SLA/禁行/产品等）
│   ├── milp_optimizer.py       # MILP路由优化（OR-Tools）
│   ├── reporting.py            # 结果汇总与导出
│   ├── models.py               # 数据模型
│   ├── utils.py                # 工具函数
│   └── main.py                 # 主程序入口
├── output/                     # 输出结果目录
│   ├── reachability_result.csv  # OD联通性判断结果
│   ├── connectivity_matrix.csv  # 全网联通矩阵
│   ├── shortest_path_result.csv # 最短路径结果
│   ├── candidate_paths_result.csv # K条候选路径及属性
│   ├── milp_solution_od.csv     # MILP：OD级分配结果
│   ├── milp_solution_path.csv   # MILP：路径级流量分配
│   ├── milp_edge_utilization.csv # MILP：边利用率
│   ├── milp_node_utilization.csv # MILP：节点利用率
│   ├── opened_lines.csv         # 开通线路及固定成本
│   └── infeasible_od_report.csv # 不可分配OD及原因
├── requirements.txt            # Python依赖
└── README.md
```

## 环境安装

需要 Python 3.10+。

```bash
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 如何运行 Demo

```bash
# 使用默认配置
python src/main.py

# 使用自定义配置文件
python src/main.py path/to/config.yaml
```

## 输入数据格式

### nodes.csv — 节点表

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| node_id | string | 是 | 节点唯一ID |
| node_name | string | 否 | 节点名称 |
| node_type | string | 否 | 节点类型（hub/sort_center） |
| region | string | 否 | 区域 |
| enabled | int | 是 | 是否启用，1=启用，0=禁用 |
| transfer_capacity | float | 否 | 节点分拣/处理能力 |
| service_products | string | 否 | 支持产品类型，用 `\|` 分隔如 `normal\|cold` |
| handling_time | float | 否 | 节点处理时长 |
| handling_cost | float | 否 | 节点处理成本 |

### edges.csv — 边表（线路）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| arc_id | string | 否 | 边ID |
| from_node | string | 是 | 起点 |
| to_node | string | 是 | 终点 |
| enabled | int | 是 | 是否启用 |
| travel_time | float | 是 | 运输时长 |
| cost | float | 是 | 单位运输成本 |
| capacity | float | 否 | 容量上限 |
| line_type | string | 否 | 线路类型（trunk/transfer） |
| fixed_cost | float | 否 | 开通固定成本 |
| min_load | float | 否 | 最小装载要求 |
| service_products | string | 否 | 支持产品类型，用 `\|` 分隔 |

### od.csv — OD需求表

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| od_id | string | 是 | OD唯一ID |
| origin | string | 是 | 起点 |
| destination | string | 是 | 终点 |
| demand | float | 是 | 需求量 |
| sla_time | float | 否 | 最大允许总时效 |
| max_transship | int | 否 | 最大中转次数 |
| product_type | string | 否 | 产品类型 |
| forbidden_nodes | string | 否 | 禁止经过节点，用 `\|` 分隔 |
| forbidden_arcs | string | 否 | 禁止经过边，如 `A->B\|C->D` |
| must_pass_nodes | string | 否 | 必须经过节点，用 `\|` 分隔 |

### products.csv — 产品类型表

| 字段 | 类型 | 说明 |
|---|---|---|
| product_type | string | 产品类型 |
| max_sla_time | float | 默认SLA |
| allowed_line_types | string | 可走线路类型 |

## 输出结果说明

| 文件 | 说明 |
|---|---|
| `reachability_result.csv` | OD联通性判断结果 |
| `connectivity_matrix.csv` | 全网联通矩阵 |
| `shortest_path_result.csv` | 最短路径结果 |
| `candidate_paths_result.csv` | K条候选路径及属性 |
| `milp_solution_od.csv` | MILP：OD级分配（状态：full_allocated/partial/infeasible） |
| `milp_solution_path.csv` | MILP：路径级流量分配 |
| `milp_edge_utilization.csv` | MILP：边利用率 |
| `milp_node_utilization.csv` | MILP：节点利用率 |
| `opened_lines.csv` | 开通线路及固定成本 |
| `infeasible_od_report.csv` | 不可分配OD及原因 |

## 模型说明

采用 **候选路径 + 连续流量分配** 的 MILP/LP 模型：

- **决策变量1**：`x_od_p` — OD分配到路径p的货量（连续 >= 0）
- **决策变量2**：`y_e` — 边是否开通（二进制，可选）
- **目标函数**：min 运输成本 + 固定开线成本（可选）
- **约束**：OD需求满足、边容量、节点处理能力（可选）、开线逻辑、最小装载（可选）

## 已实现约束

| 约束 | 状态 | 说明 |
|---|---|---|
| 边容量 | 已实现 (P0) | 路径流量之和 <= 边容量 |
| OD需求满足 | 已实现 (P0) | 分配总量 = 需求量 |
| SLA过滤 | 已实现 (P1) | 候选路径阶段过滤 |
| 最大中转次数 | 已实现 (P1) | 候选路径阶段过滤 |
| 产品适配 | 已实现 (P1) | 节点和边的service_products检查 |
| 禁止节点/边 | 已实现 (P1) | 子图过滤 |
| 必经节点 | 已实现 (P1) | 候选路径过滤 |
| 节点处理能力 | 已实现 (P1) | 中间节点流量 <= transfer_capacity |
| 固定开线成本 | 已实现 (P1) | 二进制变量 + 大M约束 |
| 最小装载 | 预留 (P2) | 可配置开关 enable_min_load |
| 部分分配 | 预留 (P2) | 可配置开关 allow_partial_fulfillment |
| 多目标优化 | 预留 (P2) | weights配置加权 |

## 配置说明 (config.yaml)

```yaml
routing:
  candidate_k: 5              # 每个OD生成的候选路径数
  shortest_path_weight: travel_time  # 最短路径权重
  default_max_hops: 5         # 默认最大跳数
  enable_sla_filter: true     # 是否启用SLA过滤
  enable_product_filter: true # 是否启用产品过滤
  enable_forbidden_filter: true  # 是否启用禁止过滤
  enable_must_pass_filter: true  # 是否启用必经过滤

optimization:
  enable_fixed_cost: true     # 是否使用固定开线成本
  enable_min_load: false      # 是否启用最小装载（P2）
  enable_node_capacity: true  # 是否启用节点能力约束
  allow_partial_fulfillment: false  # 是否允许部分分配（P2）
  big_m: 100000               # 大M常数
```

## 如何扩展

- **多商品流弧流模型**：从路径MILP扩展到arc-flow MCF
- **车辆班次决策**：增加 n_e 整数变量表示发车次数
- **主备路径**：将连续流量改为二进制路径选择
- **多周期规划**：增加时间维度
- **动态重规划**：接入实时数据流

## 常见问题

**Q: OR-Tools CBC 求解器不可用？**
A: 当 `enable_fixed_cost=true` 时需要 CBC（MILP）。代码会自动回退到 GLOP（LP），但固定成本变量将被忽略。可安装：`pip install ortools`（通常自带CBC）。

**Q: 优化无解怎么办？**
A: 检查 `infeasible_od_report.csv`。常见原因：容量不足、最小装载约束过严、产品约束导致无可用路径。可尝试关闭 `enable_min_load` 或增大容量。

**Q: 如何增加更多节点/边？**
A: 直接编辑 `data/nodes.csv` 和 `data/edges.csv`，保持列名一致即可。
