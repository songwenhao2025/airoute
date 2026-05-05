# 静态路由规划（Static Route Planning）

物流网络静态路由规划工具，基于 `networkx` + `ortools` 实现节点联通性判断、最短路径计算、候选路径生成和 MILP 路由优化。

## 目录结构

```text
project/
├── data/                       # 示例输入数据
│   ├── nodes.csv               # 节点表
│   ├── edges.csv               # 边表
│   └── od.csv                  # OD需求表
├── src/                        # 源代码
│   ├── data_loader.py          # 数据加载
│   ├── validators.py           # 数据校验
│   ├── graph_builder.py        # 图构建
│   ├── reachability.py         # 联通性判断
│   ├── shortest_path.py        # 最短路径
│   ├── candidate_paths.py      # K候选路径生成
│   ├── milp_optimizer.py       # MILP路由优化
│   ├── models.py               # 数据模型
│   ├── utils.py                # 工具函数
│   └── main.py                 # 主程序入口
├── output/                     # 输出结果目录
├── config.yaml                 # 配置文件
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

## 如何运行

```bash
# 使用默认配置
python src/main.py

# 使用自定义配置文件
python src/main.py path/to/config.yaml
```

## 输入文件格式

### nodes.csv — 节点表

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| node_id | string | 是 | 节点唯一ID |
| node_name | string | 否 | 节点名称 |
| node_type | string | 否 | 节点类型（hub/sort_center等） |
| enabled | int | 否 | 是否启用，1=启用，0=禁用 |

### edges.csv — 边表

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| from_node | string | 是 | 起点节点ID |
| to_node | string | 是 | 终点节点ID |
| enabled | int | 是 | 是否启用 |
| travel_time | float | 否 | 运输时长 |
| cost | float | 否 | 运输成本 |
| capacity | float | 否 | 容量上限 |
| line_type | string | 否 | 线路类型 |

### od.csv — OD需求表

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| od_id | string | 是 | OD唯一ID |
| origin | string | 是 | 起点节点ID |
| destination | string | 是 | 终点节点ID |
| demand | float | 是 | 需求量 |
| sla_time | float | 否 | 时效要求 |
| product_type | string | 否 | 产品类型 |

## 输出文件说明

运行后 `output/` 目录下生成：

| 文件 | 说明 |
|---|---|
| `reachability_result.csv` | OD联通性判断结果 |
| `connectivity_matrix.csv` | 全网络联通矩阵 |
| `shortest_path_result.csv` | 最短路径结果（按最后一种模式） |
| `candidate_paths_result.csv` | K条候选路径 |
| `milp_solution_od.csv` | MILP优化：OD级分配结果 |
| `milp_solution_path.csv` | MILP优化：路径级流量分配 |
| `milp_edge_utilization.csv` | MILP优化：边利用率 |

## 模块说明

| 模块 | 功能 |
|---|---|
| `data_loader.py` | 读取 CSV 数据 |
| `validators.py` | 校验数据完整性（节点、边、OD） |
| `graph_builder.py` | 构建 networkx 有向图 |
| `reachability.py` | 联通判断、路径查找、联通矩阵 |
| `shortest_path.py` | 最少跳数/最小时长/最低成本最短路径 |
| `candidate_paths.py` | K条候选路径（Yen算法），支持约束过滤 |
| `milp_optimizer.py` | 基于候选路径的 MILP 优化（OR-Tools） |

## 后续可扩展方向

- **SLA约束**：候选路径阶段按 OD 的 sla_time 过滤
- **最大中转次数**：max_hops 参数已预留
- **禁止节点/边**：forbidden_nodes / forbidden_edges 参数已预留
- **多产品类型**：不同产品走不同子图
- **多商品流模型**：从路径MILP扩展到弧流MCF
- **车辆班次决策**：增加固定开线成本和车辆数变量
- **节点处理能力约束**：增加节点吞吐上限
- **多目标优化**：成本/时效/装载率的加权优化
