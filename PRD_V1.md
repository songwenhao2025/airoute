# 物流行业静态路由规划代码生成需求文档（真实场景加强版）
## 主题：节点联通性判断 + 最短路径计算 + 候选路径生成 + MILP路由优化 + 物流业务约束扩展

---

## 1. 项目背景

我们是物流行业公司，当前在做“路由规划”项目，目标是针对**分拨中心到分拨中心的干线网络**，构建一套可落地、可迭代的路由规划能力。

当前业务希望先解决以下问题：

1. 判断节点与节点之间是否可以联通
2. 计算可行路径和最短路径
3. 为每个 OD 生成若干候选路径
4. 基于候选路径做静态路由优化
5. 在优化中逐步纳入物流业务约束，例如：
   - 时效兑现（SLA）
   - 最大中转次数
   - 线路容量
   - 车辆装载率
   - 固定开线成本
   - 不同产品类型约束
   - 部分节点/线路禁行
   - 节点分拣处理能力

项目当前以**静态规划**为主，即：
- 输入的是某个规划周期内的汇总需求
- 输出的是该周期内的推荐路由方案
- 不要求实时动态重规划
- 可以按“日/周/月”维度运行

当前希望 Claude Code 按照本需求，生成一个**Python 可运行专业运筹学算法项目**，用于构建第一版原型。

---

## 2. 项目目标

请生成一个可运行的 Python 项目，实现以下能力：

### 第一层：基础图能力
- 构建物流有向网络图
- 判断任意两个节点是否联通
- 返回一条可行路径
- 计算最短路径（跳数、时长、成本、距离）
- 生成全网联通矩阵

### 第二层：候选路径能力
- 为每个 OD 生成 K 条候选路径
- 支持按时长/成本/距离排序
- 支持路径过滤规则：
  - 最大中转次数
  - 最大总时长/距离
  - 禁止经过某些节点
  - 禁止经过某些边
  - 指定必须经过某些节点（可预留接口，核心分拨枢纽之间必须联通）

### 第三层：静态路由优化能力
基于候选路径做 MILP 优化，综合考虑：
- OD需求满足
- 边容量限制
- 节点处理能力限制
- SLA时效约束
- 最大中转次数约束
- 产品与线路适配约束
- 固定开线成本
- 装载率约束/惩罚
- 多目标优化（成本、时效、装载率、距离）

### 第四层：输出与解释能力
输出：
- OD联通性结果
- 最短路径结果
- 候选路径结果
- MILP优化结果
- 开线结果
- 边利用率
- 节点利用率
- 不可分配原因说明

---

## 3. 适用业务场景

本项目主要适用于以下场景：

- 分拨到分拨干线路由规划
- 日度/周度静态线路规划
- 干线网络联通性分析
- 路由优化方案评估
- 新线路开通/取消评估
- 不同产品的承运路由设计
- 成本与时效平衡分析

---

## 4. 技术要求

### 4.1 开发语言
- Python 3.10+

### 4.2 推荐依赖
基础图计算：
- pandas
- numpy
- networkx

优化求解：
- ortools

配置与文件：
- pyyaml
- openpyxl

可视化（可选）：
- matplotlib

### 4.3 优先原则
- 优先保证代码可运行
- 优先保证结构清晰、便于扩展
- 先实现小规模 demo
- 不要只输出伪代码
- 所有模块都要有基本示例

---

## 5. 业务对象定义

---

## 5.1 节点（Node）

节点表示物流网络中的设施点，例如：
- 分拨中心
- 枢纽（几个分拨中存在一个枢纽分拨，其他分拨通过该枢纽分拨进行运输）
- 加盟网点（如果适用，暂不考虑）

### 建议字段

| 字段名 | 类型 | 必填 | 说明 |
|---|---|---|---|
| node_id | string | 是 | 节点唯一ID |
| node_name | string | 否 | 节点名称 |
| node_type | string | 否 | 节点类型 |
| region | string | 否 | 区域 |
| enabled | int | 是 | 是否启用 |
| transfer_capacity | float | 否 | 节点分拣/处理能力 |
| service_products | string | 否 | 支持产品类型，逗号分隔 |
| handling_time | float | 否 | 节点处理时长 |
| handling_cost | float | 否 | 节点处理成本 |
| latitude | float | 否 | 节点纬度 |
| longitude | float | 否 | 节点经度 |



### 示例

```csv
node_id,node_name,node_type,region,enabled,transfer_capacity,service_products,handling_time,handling_cost,latitude,longitude
A,上海分拨,hub,上海,1,200,normal,cold,2,30.12974,31.22812
B,杭州分拨,sort_center,浙江,1,120,normal,1.5,15,30.2674,121.4737
C,南京分拨,sort_center,江苏,1,100,normal,1.5,12,30.0674,121.32667 
D,合肥分拨,sort_center,安徽,1,80,normal,1,10,31.20674,121.4737
E,武汉分拨,hub,湖北,1,150,normal,cold,2,31.2813,114.3145
```

> 注意：
> `service_products` 如果有多个值，请用统一格式，例如 `"normal|cold"`，避免 CSV 中逗号解析问题。

---

## 5.2 边（Arc / Line）

边表示一条有向的干线关系，例如：
- A -> B
- B -> D

### 建议字段

| 字段名 | 类型 | 必填 | 说明 |
|---|---|---|---|
| arc_id | string | 否 | 边ID |
| from_node | string | 是 | 起点 |
| to_node | string | 是 | 终点 |
| enabled | int | 是 | 是否启用 |
| travel_time | float | 是 | 在途运输时长 |
| cost | float | 是 | 单位运输成本 |
| capacity | float | 否 | 周期内可承载容量 |
| weight | float | 否 | 周期内可承载重量 |
| distance | float | 否 | 距离 |
| line_type | string | 否 | 线路类型 |
| min_load | float | 否 | 最小开线装载要求 |
| fixed_cost | float | 否 | 开通该线路固定成本 |
| service_products | string | 否 | 该线路支持的产品类型 |
| departure_freq | int | 否 | 周期发车频次 |
| vehicle_capacity | float | 否 | 单车容量 |
| vehicle_weight | float | 否 | 单车重量 |

### 示例

```csv
arc_id,from_node,to_node,enabled,travel_time,cost,capacity,weight,distance,line_type,min_load,fixed_cost,service_products,departure_freq,vehicle_capacity,vehicle_weight  
L1,A,B,1,5,100,40,180,trunk,10,500,normal|cold,2,20,200
L2,A,C,1,8,70,30,260,trunk,8,400,normal,2,15,100
L3,B,C,1,3,40,20,120,transfer,5,200,normal,1,20,200
L4,B,D,1,7,90,25,240,trunk,10,300,normal,1,25,100
L5,C,D,1,4,60,25,150,trunk,8,250,normal,1,20,100
L6,C,E,1,10,120,15,400,trunk,8,350,normal|cold,1,15,100
L7,D,E,1,5,50,35,200,trunk,10,300,normal,2,20,200
```

---

## 5.3 OD需求（Demand）

OD表示从一个起点节点到一个终点节点的运输需求。

### 建议字段

| 字段名 | 类型 | 必填 | 说明 |
|---|---|---|---|
| od_id | string | 是 | OD唯一ID |
| origin | string | 是 | 起点 |
| destination | string | 是 | 终点 |
| demand | float | 是 | 需求量 |
| sla_time | float | 否 | 最大允许总时效 |
| max_transship | int | 否 | 最大中转次数 |
| product_type | string | 否 | 产品类型 |
| priority | int | 否 | 优先级 |
| must_pass_nodes | string | 否 | 必须经过的节点 |
| forbidden_nodes | string | 否 | 禁止经过的节点 |
| forbidden_arcs | string | 否 | 禁止经过的边 |

### 示例

```csv
od_id,origin,destination,demand,sla_time,max_transship,product_type,priority,must_pass_nodes,forbidden_nodes,forbidden_arcs
OD1,A,D,10,20,2,normal,1,,,
OD2,A,E,15,24,3,normal,1,,,
OD3,B,E,8,18,2,normal,2,,,
OD4,A,E,5,18,2,cold,1,,C,
```

---

## 5.4 产品类型（可选单独建表）

如果希望扩展到多产品约束，可单独建一个产品表。

### 产品表示例 `products.csv`

| 字段名 | 类型 | 必填 | 说明 |
|---|---|---|---|
| product_type | string | 是 | 产品类型 |
| max_sla_time | float | 否 | 默认SLA |
| allowed_line_types | string | 否 | 可走线路类型 |
| handling_priority | int | 否 | 优先级 |

示例：

```csv
product_type,max_sla_time,allowed_line_types,handling_priority
normal,48,trunk|transfer,1
cold,24,trunk,2
```

---

## 6. 规划模型分阶段能力范围

---

## 6.1 第一阶段：基础图算法
目标：
- 先把图构建好
- 能判断联通
- 能出最短路径
- 能出候选路径

### 输出能力
- 是否联通
- 一条可行路径
- 最短路径（按跳数/时长/成本）
- 全网联通矩阵

---

## 6.2 第二阶段：路径型优化
目标：
- 基于候选路径做优化分配
- 优先实现工程上可落地的一版

### 原因
相较于直接用弧流多商品流模型：
- 更容易解释
- 更容易调试
- 更适合和业务沟通
- 便于把复杂业务约束逐步加进来

---

## 6.3 第三阶段：高级业务约束
后续可逐步加：
- 固定开线成本
- 装载率控制
- 节点处理能力
- 多产品隔离
- 班次/车辆数决策
- 多目标优化

---

## 7. 项目目录要求

请生成如下项目结构：

```text
project/
├── data/
│   ├── nodes.csv
│   ├── edges.csv
│   ├── od.csv
│   ├── products.csv
│   └── config.yaml
├── src/
│   ├── data_loader.py
│   ├── validators.py
│   ├── graph_builder.py
│   ├── reachability.py
│   ├── shortest_path.py
│   ├── candidate_paths.py
│   ├── path_filters.py
│   ├── milp_optimizer.py
│   ├── reporting.py
│   ├── models.py
│   ├── utils.py
│   └── main.py
├── output/
│   ├── reachability_result.csv
│   ├── shortest_path_result.csv
│   ├── candidate_paths_result.csv
│   ├── milp_solution_od.csv
│   ├── milp_solution_path.csv
│   ├── milp_edge_utilization.csv
│   ├── milp_node_utilization.csv
│   ├── opened_lines.csv
│   └── infeasible_od_report.csv
├── requirements.txt
└── README.md
```

---

## 8. 第一部分：联通性判断模块

### 8.1 目标
实现：
- 节点是否可达
- 返回一条路径
- 批量 OD 联通判断
- 全网联通矩阵

### 8.2 函数要求

```python
build_graph(nodes_df, edges_df) -> nx.DiGraph
is_reachable(graph, origin, destination) -> bool
find_any_path(graph, origin, destination) -> list[str] | None
batch_reachability(graph, od_df) -> pd.DataFrame
generate_connectivity_matrix(graph, nodes_df) -> pd.DataFrame
```

### 8.3 业务规则
- 仅使用 `enabled=1` 的节点和边
- 若 origin/destination 不存在，返回异常说明
- 联通判断只做网络结构判断，不考虑容量

---

## 9. 第二部分：最短路径计算模块

### 9.1 目标
支持：
1. 最少跳数路径
2. 最小时长路径
3. 最低成本路径

### 9.2 函数要求

```python
find_shortest_path_by_hops(graph, origin, destination) -> dict
find_shortest_path_by_weight(graph, origin, destination, weight="travel_time") -> dict
batch_shortest_paths(graph, od_df, mode="travel_time") -> pd.DataFrame
```

### 9.3 输出字段
- od_id
- origin
- destination
- reachable
- path
- hop_count
- total_travel_time
- total_cost
- total_handling_time
- total_handling_cost
- total_time
- total_cost_all_in
- shortest_mode

---

## 10. 第三部分：候选路径生成模块

### 10.1 目标
为每个 OD 生成 K 条候选路径，用于后续优化。

### 10.2 推荐算法
- `networkx.shortest_simple_paths`

### 10.3 函数要求

```python
generate_k_candidate_paths(
    graph,
    origin,
    destination,
    k=5,
    weight="travel_time",
    max_hops=None,
    max_total_time=None,
    forbidden_nodes=None,
    forbidden_edges=None,
    must_pass_nodes=None,
    product_type=None
) -> list[dict]
```

```python
batch_generate_candidate_paths(
    graph,
    od_df,
    k=5,
    weight="travel_time"
) -> pd.DataFrame
```

### 10.4 每条路径需要计算的属性
- `path_id`
- `path`
- `hop_count`
- `transship_count`
- `total_line_travel_time`
- `total_line_cost`
- `total_handling_time`
- `total_handling_cost`
- `total_time`
- `total_cost_all_in`
- `feasible_sla`
- `feasible_product`

### 10.5 候选路径过滤规则
需要支持：
- 最大中转次数
- 最大总时长
- 禁止节点
- 禁止边
- 必经节点
- 产品类型与节点/边适配性检查

---

## 11. 第四部分：MILP路由优化模块

---

## 11.1 总体目标
基于候选路径做静态路由优化，输出每个 OD 的路径分配方案。

---

## 11.2 第一版建议建模方式
采用：

> **候选路径 + 连续流量分配的 MILP / LP 模型**

即：
- 对每个 OD 的候选路径进行分配
- 可以允许一个 OD 拆分到多条路径
- 后续再扩展为“单一路径选择”或“主备路径”

---

## 11.3 决策变量

### 变量1：路径分配流量
对于每个 OD 的每条候选路径：

\[
x_{od,p} \ge 0
\]

表示：
- OD `od` 分配到路径 `p` 的货量

### 变量2：线路开通变量（扩展）
对于每条边：

\[
y_e \in \{0,1\}
\]

表示：
- 是否启用/开通该线路

如果路径经过该边，且有流量，则该边必须被开通。

### 变量3：可选班次/车辆数变量（预留）
对每条边：

\[
n_e \in \mathbb{Z}_{+}
\]

表示该周期内发车次数或车辆数。  
第一版可不实现，但请预留结构。

---

## 11.4 目标函数建议

第一版支持加权目标：

\[
\min \sum_{od,p} c_{od,p} x_{od,p}
+ \alpha \sum_e fixed\_cost_e \cdot y_e
+ \beta \cdot sla\_penalty
+ \gamma \cdot load\_penalty
\]

其中：
- `运输成本`
- `固定开线成本`
- `超SLA惩罚`
- `低装载率惩罚`

### 第一版至少实现
- 运输成本最小
- 可选加入固定开线成本

### 第二版预留
- 时效罚金
- 装载率罚金
- 多目标加权

---

## 11.5 约束条件

### 约束1：OD需求满足
每个 OD 的流量分配总量等于需求量：

\[
\sum_{p \in P(od)} x_{od,p} = demand_{od}
\]

若希望允许部分未分配，可扩展：
- 增加 `unserved_od` 变量
- 并附上大罚金

---

### 约束2：边容量约束
对每一条边：

\[
\sum_{od}\sum_{p: e \in p} x_{od,p} \le capacity_e
\]

---

### 约束3：节点处理能力约束
对每个节点：
通过该节点中转/处理的货量不超过处理能力。

\[
\sum_{od}\sum_{p: v \in internal(path)} x_{od,p} \le transfer\_capacity_v
\]

说明：
- 起点和终点是否算处理量，可做配置
- 第一版可只统计中间节点

---

### 约束4：开线逻辑约束
如果某条边有流量，则必须开线：

\[
\sum_{od}\sum_{p:e \in p} x_{od,p} \le M \cdot y_e
\]

其中 `M` 为足够大的常数。

---

### 约束5：最小装载要求（可选）
如果一条线路被开通，则需要达到最小装载量：

\[
\sum_{od}\sum_{p:e \in p} x_{od,p} \ge min\_load_e \cdot y_e
\]

说明：
- 这个约束很符合物流业务
- 可以避免为很小货量开线
- 但可能增加不可行风险
- 第一版建议做成可配置开关

---

### 约束6：SLA约束
如果某条候选路径总时长超过该 OD SLA，则该路径不可用。

两种实现方式：
1. 候选路径生成阶段直接过滤
2. MILP阶段强制该路径流量为0

建议第一版采用方式1。

---

### 约束7：最大中转次数约束
若某条路径中转次数超过 OD 允许值，则该路径不可用。  
同样建议在候选路径阶段过滤。

---

### 约束8：产品适配约束
若某路径中任一节点或边不支持该产品，则该路径不可用。

例如：
- 冷链产品只能走支持 `cold` 的线路和节点

建议在候选路径生成阶段校验。

---

## 12. 输出要求

---

## 12.1 OD级结果 `milp_solution_od.csv`

| 字段名 | 说明 |
|---|---|
| od_id | OD编号 |
| origin | 起点 |
| destination | 终点 |
| demand | 需求量 |
| allocated_demand | 已分配量 |
| unserved_demand | 未分配量 |
| average_cost | 平均成本 |
| average_time | 平均时长 |
| status | full_allocated / partial / infeasible |

---

## 12.2 路径级结果 `milp_solution_path.csv`

| 字段名 | 说明 |
|---|---|
| od_id | OD编号 |
| path_id | 路径编号 |
| path | 路径 |
| allocated_flow | 分配量 |
| unit_cost | 单位成本 |
| total_cost | 总成本 |
| total_time | 总时长 |
| transship_count | 中转次数 |

---

## 12.3 边利用率结果 `milp_edge_utilization.csv`

| 字段名 | 说明 |
|---|---|
| arc_id | 边ID |
| from_node | 起点 |
| to_node | 终点 |
| capacity | 容量 |
| used_capacity | 已用容量 |
| utilization_rate | 利用率 |
| opened | 是否开通 |

---

## 12.4 节点利用率结果 `milp_node_utilization.csv`

| 字段名 | 说明 |
|---|---|
| node_id | 节点ID |
| transfer_capacity | 节点处理能力 |
| used_transfer | 使用量 |
| utilization_rate | 利用率 |

---

## 12.5 开线结果 `opened_lines.csv`

| 字段名 | 说明 |
|---|---|
| arc_id | 边ID |
| opened | 是否开通 |
| fixed_cost | 固定成本 |
| total_flow | 总流量 |

---

## 12.6 不可分配说明 `infeasible_od_report.csv`

| 字段名 | 说明 |
|---|---|
| od_id | OD编号 |
| infeasible_reason | 不可分配原因 |
| detail | 详细说明 |

可能原因：
- 起终点不联通
- 无满足SLA路径
- 无满足产品约束路径
- 候选路径为空
- 容量不足
- 节点处理能力不足
- 最小装载约束导致无解

---

## 13. 数据校验要求

### 13.1 节点表
- `node_id` 唯一且非空
- `enabled` 只能为 0/1
- `transfer_capacity >= 0`
- `handling_time >= 0`
- `handling_cost >= 0`

### 13.2 边表
- 起点终点必须存在于节点表
- `enabled` 只能为 0/1
- `travel_time >= 0`
- `cost >= 0`
- `capacity >= 0`
- `fixed_cost >= 0`
- `min_load >= 0`
- 若 `enabled=1`，建议必须有 `travel_time` 和 `cost`

### 13.3 OD表
- `od_id` 唯一
- `origin/destination` 存在于节点表
- `demand > 0`
- `sla_time >= 0`
- `max_transship >= 0`

### 13.4 产品兼容
- OD的 `product_type` 必须在产品表中存在（若产品表启用）
- 路径中的边/节点需支持该产品

---

## 14. 模块设计要求

### 14.1 `data_loader.py`
负责：
- 读取 CSV / YAML
- 统一类型转换
- 返回 DataFrame 和 config

### 14.2 `validators.py`
负责：
- 字段存在性
- 数据合法性
- 业务一致性校验

### 14.3 `graph_builder.py`
负责：
- 使用 `networkx.DiGraph` 构建图
- 为边挂载属性
- 为节点挂载属性

### 14.4 `reachability.py`
负责：
- 联通性判断
- 任意路径查找
- 批量联通判断
- 联通矩阵

### 14.5 `shortest_path.py`
负责：
- 最少跳数
- 最小时长
- 最低成本
- 聚合节点处理时长和处理成本

### 14.6 `path_filters.py`
负责路径过滤：
- 最大中转次数过滤
- SLA过滤
- 禁止节点
- 禁止边
- 必经节点
- 产品适配校验

### 14.7 `candidate_paths.py`
负责：
- K候选路径生成
- 路径属性计算
- 路径过滤调用
- 生成候选路径结果表

### 14.8 `milp_optimizer.py`
负责：
- 路径型 MILP 模型构建
- 调用 OR-Tools 求解
- 输出 OD结果、路径结果、边利用率、节点利用率、开线结果

### 14.9 `reporting.py`
负责：
- 汇总输出
- 不可行原因分析
- 结果导出

### 14.10 `main.py`
完整执行流程：
1. 读取配置
2. 读取数据
3. 数据校验
4. 构建图
5. 联通性判断
6. 最短路径计算
7. 候选路径生成
8. 路径过滤
9. MILP优化
10. 导出结果
11. 打印关键摘要

---

## 15. 配置文件要求 `config.yaml`

请生成类似如下配置：

```yaml
input:
  nodes_file: data/nodes.csv
  edges_file: data/edges.csv
  od_file: data/od.csv
  products_file: data/products.csv

output:
  output_dir: output/

routing:
  candidate_k: 5
  shortest_path_weight: travel_time
  default_max_hops: 5
  enable_sla_filter: true
  enable_product_filter: true
  enable_forbidden_filter: true
  enable_must_pass_filter: true

optimization:
  solver: ortools
  objective: total_cost
  enable_fixed_cost: true
  enable_min_load: false
  enable_node_capacity: true
  allow_partial_fulfillment: false
  big_m: 100000

weights:
  transport_cost_weight: 1.0
  fixed_cost_weight: 1.0
  sla_penalty_weight: 1000.0
  low_load_penalty_weight: 100.0
```

---

## 16. 示例数据要求

请生成一套小型 demo 数据，至少包含：

### 节点
- A, B, C, D, E

### 边
- A->B
- A->C
- B->C
- B->D
- C->D
- C->E
- D->E

### OD
- OD1: A->D, 10
- OD2: A->E, 15
- OD3: B->E, 8
- OD4: A->E, 5, cold

并设置：
- 不同边容量
- 不同边成本和时长
- 至少一条线路支持 cold
- 至少一条线路不支持 cold
- 至少一个节点有处理能力上限

这样方便验证：
- 联通性
- 最短路径
- 路径过滤
- 产品约束
- 容量共享
- 节点能力约束
- 固定开线约束

---

## 17. README要求

请生成 README，至少包含：

1. 项目简介
2. 业务背景
3. 目录结构
4. 环境安装
5. 依赖安装
6. 如何运行 demo
7. 输入数据格式说明
8. 输出结果说明
9. 模型说明
10. 已实现约束说明
11. 如何扩展
12. 常见问题

---

## 18. requirements.txt

至少包含：

```txt
pandas
numpy
networkx
ortools
pyyaml
openpyxl
```

---

## 19. 代码质量要求

请生成代码时满足以下要求：

- 所有文件代码完整，不要省略
- 代码能直接运行
- 有必要注释
- 不要只给伪代码
- 函数职责清晰
- 有基本异常处理
- 尽量参数化
- 支持从 config 读取
- 结果输出到 CSV

---

## 20. 建模实现优先级要求

请按以下优先级实现：

### P0：必须实现
- 联通性判断
- 最短路径
- K候选路径生成
- 候选路径基础过滤
- 路径型 MILP 优化
- 边容量约束
- OD需求满足
- 成本最小目标
- 输出 OD级、路径级、边利用率结果

### P1：优先实现
- SLA过滤
- 最大中转次数过滤
- 产品类型适配过滤
- 节点处理能力约束
- 固定开线成本变量

### P2：预留接口即可
- 最小装载率/最小开线货量
- 部分分配
- 班次/车辆数变量
- 多目标优化
- 多商品流弧流模型

---

## 21. 给 Claude Code 的明确实现指令

请基于本需求，直接生成一个完整、可运行的 Python 项目。  
要求：

### 必须生成
1. 完整目录结构
2. 所有 `.py` 文件的完整代码
3. `requirements.txt`
4. `README.md`
5. `config.yaml`
6. `data/` 目录下的示例数据
7. `main.py` 可直接运行
8. 输出 CSV 文件到 `output/`

### 必须实现的核心能力
- 构建物流网络图
- 联通性判断
- 一条可行路径返回
- 最少跳数最短路径
- 最小时长最短路径
- 最低成本最短路径
- 候选路径生成
- 候选路径过滤
- 路径型 MILP 优化
- 边容量约束
- 节点处理能力约束（至少基础版）
- 固定开线成本（至少基础版）
- 输出解释性结果报表

### 技术要求
- 使用 `pandas + networkx + ortools`
- 先保证 demo 能跑通
- 代码工程化
- 方便后续扩展
- 不要只输出伪代码，请输出完整代码

---
```

如果你愿意，我还可以继续帮你补两份非常实用的材料：

1. **“Claude Code 分步骤执行提示词版”**  
   让 Claude 按“先搭框架、再写模块、再联调”的方式生成，成功率更高

2. **“更贴近物流真实业务的模型说明文档”**  
   包含：
   - 为什么先用候选路径 + MILP
   - 为什么不是一上来就多商品流
   - SLA、装载率、固定开线成本如何进入模型
   - 适合对业务/IT解释的版本

如果你要，直接回复我：

**“继续给我 Claude Code 分步骤执行提示词版”**  
或者  
**“继续给我模型说明文档版”**