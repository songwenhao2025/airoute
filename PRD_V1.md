```markdown
# 静态路由规划代码生成需求文档（扩展版）
## 主题：节点联通性判断 + 最短路径计算 + 候选路径生成 + MILP路由优化

---

## 1. 项目背景

我们是物流行业，当前在做“静态路由规划”项目。  
目标是针对物流网络中的分拨中心等节点，建立一套可扩展的基础路由计算能力。

项目希望分阶段实现：

### 第一阶段：基础图计算能力
- 判断节点之间是否联通
- 返回一条可行路径
- 计算最短路径（最少跳数 / 最小时长 / 最低成本）
- 批量生成 OD 路由结果
- 生成全网络联通矩阵

### 第二阶段：候选路径生成能力
- 为每个 OD 生成 K 条候选路径
- 支持按不同权重生成路径
- 支持路径约束（最大中转次数、禁止节点、禁止边等）

### 第三阶段：MILP 路由优化能力
- 基于候选路径，进行 OD 分配优化
- 考虑容量、成本、时效、装载率等因素
- 支持多 OD 共享容量
- 输出最优路径分配结果

当前希望 Claude Code 帮我们直接生成一个**可运行的 Python 项目**，包含上述模块的基础实现框架和第一版可运行代码。

---

## 2. 项目目标

请帮我们生成一个 Python 项目，实现以下功能：

1. 读取节点、边、OD需求数据
2. 构建物流网络有向图
3. 判断任意两个节点是否联通
4. 返回一条可行路径
5. 计算最短路径：
   - 最少跳数最短路径
   - 最小时长最短路径
   - 最低成本最短路径
6. 为每个 OD 生成 K 条候选路径
7. 基于候选路径做 MILP 路由优化
8. 输出：
   - OD 联通性结果
   - 最短路径结果
   - 候选路径结果
   - MILP 优化结果
9. 代码模块化，便于后续扩展到：
   - SLA约束
   - 最大中转次数约束
   - 禁止经过某些节点/边
   - 多产品约束
   - 多商品流模型
   - 固定发车班次 / 车辆数决策

---

## 3. 技术要求

### 3.1 开发语言
- Python 3.10+

### 3.2 推荐依赖
基础部分：
- pandas
- networkx
- numpy

优化部分（二选一或都支持）：
- ortools
- pulp

推荐优先：
- 图计算：`networkx`
- MILP求解：`ortools.linear_solver`

### 3.3 工程要求
请生成的是**可运行代码**，不要只写伪代码。  
要求：
- 有清晰项目目录
- 有模块划分
- 有输入输出示例
- 有 README
- 有异常处理
- 有数据校验
- 有简单注释
- 能够直接运行 demo

---

## 4. 业务定义

### 4.1 节点（Node）
节点表示物流网络中的设施点，例如：
- 分拨中心
- 转运中心
- 枢纽
- 区域中心

每个节点至少有：
- `node_id`
- `node_name`
- `enabled`

### 4.2 边（Arc / Edge）
边表示一条有向的干线关系，例如：
- A -> B

边属性包括但不限于：
- `from_node`
- `to_node`
- `enabled`
- `travel_time`
- `cost`
- `capacity`
- `line_type`

### 4.3 OD需求（Demand）
OD需求表示从起点到终点的运输需求，例如：
- A -> D，需求量 10
- A -> E，需求量 15

字段建议：
- `od_id`
- `origin`
- `destination`
- `demand`
- `sla_time`
- `product_type`

---

## 5. 总体模块设计

请按如下目录生成代码：

```text
project/
├── data/
│   ├── nodes.csv
│   ├── edges.csv
│   ├── od.csv
│   └── config.yaml
├── src/
│   ├── data_loader.py
│   ├── validators.py
│   ├── graph_builder.py
│   ├── reachability.py
│   ├── shortest_path.py
│   ├── candidate_paths.py
│   ├── milp_optimizer.py
│   ├── models.py
│   ├── utils.py
│   └── main.py
├── output/
│   ├── reachability_result.csv
│   ├── shortest_path_result.csv
│   ├── candidate_paths_result.csv
│   ├── milp_solution_od.csv
│   └── milp_solution_path.csv
├── requirements.txt
└── README.md
```

---

## 6. 输入数据设计

### 6.1 节点表 `nodes.csv`

| 字段名 | 类型 | 必填 | 说明 |
|---|---|---|---|
| node_id | string | 是 | 节点ID |
| node_name | string | 否 | 节点名称 |
| node_type | string | 否 | 节点类型 |
| enabled | int | 否 | 是否启用，1/0 |

示例：

```csv
node_id,node_name,node_type,enabled
A,上海分拨,hub,1
B,杭州分拨,sort_center,1
C,南京分拨,sort_center,1
D,合肥分拨,sort_center,1
E,武汉分拨,hub,1
```

### 6.2 边表 `edges.csv`

| 字段名 | 类型 | 必填 | 说明 |
|---|---|---|---|
| from_node | string | 是 | 起点 |
| to_node | string | 是 | 终点 |
| enabled | int | 是 | 是否启用 |
| travel_time | float | 否 | 运输时长 |
| cost | float | 否 | 运输成本 |
| capacity | float | 否 | 容量 |
| line_type | string | 否 | 线路类型 |

示例：

```csv
from_node,to_node,enabled,travel_time,cost,capacity,line_type
A,B,1,5,1000,20,trunk
B,C,1,4,800,20,trunk
C,D,1,6,1200,15,trunk
A,C,1,8,1300,10,trunk
B,D,1,7,1500,10,trunk
D,E,1,5,900,20,trunk
C,E,1,10,1600,12,trunk
```

### 6.3 OD需求表 `od.csv`

| 字段名 | 类型 | 必填 | 说明 |
|---|---|---|---|
| od_id | string | 是 | OD ID |
| origin | string | 是 | 起点 |
| destination | string | 是 | 终点 |
| demand | float | 是 | 需求量 |
| sla_time | float | 否 | 时效要求 |
| product_type | string | 否 | 产品类型 |

示例：

```csv
od_id,origin,destination,demand,sla_time,product_type
OD1,A,D,10,20,normal
OD2,A,E,15,24,normal
OD3,B,E,8,18,normal
```

---

## 7. 第一部分：联通性判断模块

### 7.1 目标
实现基础联通性判断：
- 从 origin 是否可以到达 destination
- 返回一条路径
- 支持批量 OD

### 7.2 需要实现的函数

```python
build_graph(nodes_df, edges_df) -> nx.DiGraph
is_reachable(graph, origin, destination) -> bool
find_path(graph, origin, destination) -> list[str] | None
batch_reachability(graph, od_df) -> pd.DataFrame
generate_connectivity_matrix(graph, nodes_df) -> pd.DataFrame
```

### 7.3 说明
- 只使用 `enabled=1` 的节点和边
- 如果路径不存在，则返回不可达

---

## 8. 第二部分：最短路径计算模块

### 8.1 目标
实现三类最短路径计算：

1. **最少跳数路径**
2. **最小时长路径**
3. **最低成本路径**

### 8.2 需要实现的函数

```python
find_shortest_path_by_hops(graph, origin, destination) -> dict
find_shortest_path_by_weight(graph, origin, destination, weight="travel_time") -> dict
batch_shortest_paths(graph, od_df, mode="travel_time") -> pd.DataFrame
```

### 8.3 输出格式要求
返回字段建议：

| 字段名 | 说明 |
|---|---|
| origin | 起点 |
| destination | 终点 |
| path | 路径 |
| reachable | 是否可达 |
| hop_count | 跳数 |
| total_travel_time | 总时长 |
| total_cost | 总成本 |
| shortest_mode | 计算模式 |

### 8.4 示例
例如：
- 最少跳数：A -> C -> E
- 最小时长：A -> B -> D -> E
- 最低成本：A -> C -> D -> E

---

## 9. 第三部分：候选路径生成模块

### 9.1 目标
为每个 OD 生成 K 条候选路径，用于后续 MILP 选路。

### 9.2 推荐实现
建议基于：
- `networkx.shortest_simple_paths`

### 9.3 需要实现的函数

```python
generate_k_candidate_paths(
    graph,
    origin,
    destination,
    k=3,
    weight="travel_time",
    max_hops=None,
    forbidden_nodes=None,
    forbidden_edges=None
) -> list[dict]
```

```python
batch_generate_candidate_paths(
    graph,
    od_df,
    k=3,
    weight="travel_time"
) -> pd.DataFrame
```

### 9.4 输出字段建议

| 字段名 | 说明 |
|---|---|
| od_id | OD编号 |
| origin | 起点 |
| destination | 终点 |
| path_id | 候选路径编号 |
| path | 路径 |
| hop_count | 跳数 |
| total_travel_time | 总时长 |
| total_cost | 总成本 |

### 9.5 约束扩展
请预留这些约束参数：
- `max_hops`
- `max_total_time`
- `forbidden_nodes`
- `forbidden_edges`

---

## 10. 第四部分：MILP路由优化模块

### 10.1 目标
基于候选路径做路径选择优化。

### 10.2 问题描述
每个 OD 会有若干条候选路径。  
需要从中选择最优路径分配方案，使得：

- 满足 OD 需求
- 不超过边容量
- 尽量降低总成本
- 可支持时效约束

### 10.3 第一版建模方式
建议第一版使用：

> **候选路径 + MILP 选路模型**

而不是直接上弧流多商品流，因为：
- 更易工程化
- 更好解释
- 更适合先落地 demo

### 10.4 决策变量

#### 路径流量变量
对每个 OD、每条候选路径：

```python
x[od_id, path_id] >= 0
```

表示：
- OD 的多少需求量分配到该候选路径上

如果想做“单一路径唯一选择”，可增加：

```python
y[od_id, path_id] in {0,1}
```

但第一版可以先只做连续流量分配。

### 10.5 目标函数
最小化总运输成本：

\[
\min \sum_{od} \sum_{p \in P(od)} cost_{od,p} \cdot x_{od,p}
\]

可扩展：
- 时效罚金
- 换装罚金
- 装载率奖励/惩罚

### 10.6 约束条件

#### 1）需求满足约束
每个 OD 的所有候选路径分配量之和 = 需求量

\[
\sum_{p \in P(od)} x_{od,p} = demand_{od}
\]

#### 2）边容量约束
对每一条边，经过该边的所有 OD 路径流量之和不能超过边容量

\[
\sum_{od}\sum_{p: e \in p} x_{od,p} \le capacity_e
\]

#### 3）非负约束

\[
x_{od,p} \ge 0
\]

#### 4）可选：时效约束
如果某条路径总时长超过该 OD SLA，则该路径不能使用：
- 可在候选路径生成阶段过滤
- 或在 MILP 中设置 `x=0`

### 10.7 需要实现的函数

```python
solve_path_based_milp(
    candidate_paths_df,
    od_df,
    edges_df,
    objective="cost"
) -> tuple[pd.DataFrame, pd.DataFrame]
```

输出：
1. OD级分配结果
2. 路径级分配结果

---

## 11. MILP输出要求

### 11.1 OD级输出 `milp_solution_od.csv`

| 字段名 | 说明 |
|---|---|
| od_id | OD编号 |
| origin | 起点 |
| destination | 终点 |
| demand | 需求 |
| allocated_demand | 已分配需求 |
| status | 是否完成分配 |

### 11.2 路径级输出 `milp_solution_path.csv`

| 字段名 | 说明 |
|---|---|
| od_id | OD编号 |
| path_id | 候选路径编号 |
| path | 路径 |
| allocated_flow | 分配量 |
| unit_cost | 单位成本 |
| total_cost | 总成本 |

### 11.3 边利用率输出（建议附加）
建议增加：
`milp_edge_utilization.csv`

字段：
- `from_node`
- `to_node`
- `capacity`
- `used_capacity`
- `utilization_rate`

---

## 12. 数据校验要求

### 12.1 节点表
- `node_id` 不可为空
- `node_id` 唯一

### 12.2 边表
- `from_node` / `to_node` 不可为空
- 起止节点必须存在于节点表
- `enabled` 只能是 0/1
- `travel_time` / `cost` / `capacity` 非负

### 12.3 OD表
- `od_id` 唯一
- `origin` / `destination` 不可为空
- 起终点必须在节点表
- `demand` > 0

### 12.4 候选路径数据
- 每个 OD 至少可有 0~K 条路径
- 路径中相邻节点必须构成有效边

---

## 13. 模块实现要求

### 13.1 `data_loader.py`
负责：
- 读取 CSV
- 返回 DataFrame

### 13.2 `validators.py`
负责：
- 字段校验
- 数据合法性检查

### 13.3 `graph_builder.py`
负责：
- 创建 `networkx.DiGraph`
- 加载边属性：`travel_time`, `cost`, `capacity`

### 13.4 `reachability.py`
负责：
- 联通判断
- 路径查找
- OD批量联通
- 联通矩阵

### 13.5 `shortest_path.py`
负责：
- 最少跳数路径
- 权重最短路径（时长、成本）
- 批量最短路径输出

### 13.6 `candidate_paths.py`
负责：
- K候选路径生成
- 路径属性聚合
- 过滤不合法路径

### 13.7 `milp_optimizer.py`
负责：
- 路径型 MILP 建模
- 调用 OR-Tools 求解
- 输出 OD级、路径级、边利用率结果

### 13.8 `main.py`
主流程：
1. 读取数据
2. 校验数据
3. 构建图
4. 计算联通性
5. 计算最短路径
6. 生成候选路径
7. 执行 MILP 优化
8. 输出结果文件

---

## 14. 示例业务网络

请在示例数据中内置一个小型 demo 网络，例如：

边：
- A -> B, time=5, cost=100
- A -> C, time=8, cost=70
- B -> C, time=3, cost=40
- B -> D, time=7, cost=90
- C -> D, time=4, cost=60
- C -> E, time=10, cost=120
- D -> E, time=5, cost=50

容量：
- A->B: 20
- A->C: 20
- B->C: 15
- B->D: 10
- C->D: 20
- C->E: 10
- D->E: 25

OD需求：
- OD1: A -> D, demand=10
- OD2: A -> E, demand=15
- OD3: B -> E, demand=8

这样可以用于：
- 联通判断
- 最短路径
- 候选路径
- 容量共享 MILP

---

## 15. README要求

请生成 README，内容包括：

1. 项目简介
2. 目录结构
3. 环境安装
4. 依赖安装命令
5. 如何运行
6. 输入文件格式说明
7. 输出文件说明
8. 示例运行结果说明
9. 后续可扩展方向说明

---

## 16. requirements.txt 要求

建议至少包含：

```txt
pandas
numpy
networkx
ortools
pyyaml
openpyxl
```

如使用 pulp，也可加：
```txt
pulp
```

---

## 17. 配置文件要求

建议生成 `config.yaml`，配置示例：

```yaml
input:
  nodes_file: data/nodes.csv
  edges_file: data/edges.csv
  od_file: data/od.csv

output:
  output_dir: output/

routing:
  candidate_k: 3
  shortest_path_weight: travel_time
  max_hops: 5

optimization:
  objective: cost
  solver: ortools
```

主程序优先从配置文件读取参数。

---

## 18. 代码质量要求

请生成的代码满足以下要求：

- 可直接运行
- 不只是伪代码
- 尽量工程化
- 函数职责清晰
- 关键地方有注释
- 有异常处理
- 输出结果到 CSV
- 尽量少写死参数
- 支持从 config 读取

---

## 19. 扩展要求（请预留接口）

虽然第一版先实现基础功能，但请在代码结构中预留这些扩展能力：

### 19.1 路径约束
- 最大中转次数
- 最大总时长
- 禁止经过某些节点
- 禁止经过某些边

### 19.2 OD级差异化约束
- 不同 OD 有不同 SLA
- 不同 OD 有不同产品类型
- 某些 OD 不能走某些边

### 19.3 优化目标扩展
- 成本最小
- 时效最优
- 多目标加权
- 载重利用率优化

### 19.4 模型扩展
- 从候选路径MILP扩展到多商品流 MCF
- 增加车辆班次变量
- 增加固定开线成本
- 增加节点处理能力约束

---

## 20. 给 Claude Code 的最终明确指令

请基于以上需求，直接生成一个完整的、可运行的 Python 项目，包含以下内容：

### 必须输出
1. 完整项目目录结构
2. 所有 `.py` 文件完整代码
3. `requirements.txt`
4. `README.md`
5. `config.yaml`
6. `data/` 目录下的示例 CSV 数据
7. 主程序运行方式
8. 输出结果文件保存逻辑

### 必须实现
- 节点联通性判断
- 一条可行路径返回
- 最少跳数最短路径
- 最小时长最短路径
- 最低成本最短路径
- K候选路径生成
- 基于候选路径的 MILP 路由优化
- 输出 OD级和路径级优化结果
- 输出边利用率结果

### 开发要求
- 使用 `pandas + networkx + ortools`
- 优先保证代码可运行
- 先做小型 demo 版本
- 代码清晰、便于后续扩展
- 加入必要的数据校验和异常处理
- 不要只输出伪代码，请直接输出完整代码

---