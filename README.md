# Darwin Shell Script Evolution Agent

基于达尔文进化算法的 Shell 脚本演化代理，通过自然选择算法不断重组和变异生成用于系统自动化维护的 Shell 脚本。

## 功能特性

- 🧬 **遗传算法** - 基于基因编码 Shell 脚本构建块
- 🔀 **变异与交叉** - 自然选择驱动脚本进化
- 🖥️ **SSH 远程执行** - 通过 SSH 在目标机器运行脚本
- ⚡ **适应度函数** - 基于执行速度和准确率打分
- 🎯 **端口扫描任务** - 批量检测异常端口

## 核心模块

| 文件 | 功能 |
|------|------|
| [main.py](file:///Users/eden/solo-project/iaoben-tubian/main.py) | 命令行接口 |
| [config.py](file:///Users/eden/solo-project/iaoben-tubian/config.py) | 配置管理 |
| [genome.py](file:///Users/eden/solo-project/iaoben-tubian/genome.py) | 基因组表示与遗传算子 |
| [ssh_executor.py](file:///Users/eden/solo-project/iaoben-tubian/ssh_executor.py) | SSH 执行器 |
| [fitness.py](file:///Users/eden/solo-project/iaoben-tubian/fitness.py) | 适应度评估 |
| [evolution.py](file:///Users/eden/solo-project/iaoben-tubian/evolution.py) | 进化算法引擎 |

## 安装依赖

```bash
pip3 install -r requirements.txt
```

## 使用方法

### 1. 查看帮助信息

```bash
python3 main.py info
```

### 2. 测试 SSH 连接

```bash
python3 main.py --host localhost --username your_user test-connection
```

### 3. 配置任务参数

```bash
python3 main.py configure --expected-ports 22,80 --target-ports 22,80,443,3306,6379
```

### 4. 运行进化过程

```bash
python3 main.py --host your-server.com --username root evolve \
  --generations 50 \
  --population 20 \
  --mutation-rate 0.15 \
  --output-dir ./output
```

### 5. 执行脚本

```bash
python3 main.py --host your-server.com run-script --script ./output/best_script.sh
```

## 进化算法参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| population_size | 20 | 种群大小 |
| max_generations | 50 | 最大进化代数 |
| mutation_rate | 0.15 | 变异率 |
| crossover_rate | 0.8 | 交叉率 |
| elite_size | 3 | 精英保留数量 |
| tournament_size | 5 | 锦标赛选择大小 |

## 适应度计算

适应度分数由两部分组成：
- **准确率 (60%) - F1 分数（精确率和召回率的调和平均
- **速度 (40%) - 执行时间归一化分数** - 执行时间越短分数越高

## 基因构建块

包含 176 个 Shell 构建块，包括：
- 基础命令：echo, cat, grep, awk, sed, netstat, ss, lsof, nmap, nc
- 控制结构：for, while, if, then, else, fi
- 管道和重定向：|, >, >>, 2>&1
- 端口相关：22, 80, 443, 3306, 6379, 8080
- 状态关键词：LISTEN, ESTABLISHED, OPEN, CLOSED

## 项目结构

```
iaoben-tubian/
├── main.py              # 命令行入口
├── config.py            # 配置文件
├── genome.py           # 基因组模块
├── ssh_executor.py     # SSH 执行模块
├── fitness.py          # 适应度评估
├── evolution.py        # 进化引擎
├── requirements.txt     # 依赖包
├── test_genome.py    # 测试脚本
├── examples/           # 示例脚本
│   └── example_port_scan.sh
└── output/           # 输出目录（自动创建）
└── best_script_*.sh  # 最优脚本
└── best_script_*_info.txt # 脚本信息
```

## 工作原理

1. **初始化种群**：随机生成初始种群，每个个体是一组 Shell 构建块的组合
2. **脚本生成**：将基因序列解码为可执行的 Shell 脚本
3. **远程执行**：通过 SSH 在目标机器执行脚本
4. **适应度评估**：基于执行结果计算准确率和速度
5. **选择**：使用锦标赛选择优秀个体
6. **交叉**：父母基因重组产生后代
7. **变异**：随机改变基因增加多样性
8. **进化**：重复步骤 2-7 直到达到终止条件

## 示例

### 示例 示例端口扫描脚本

```bash
#!/bin/bash
set -e

RESULT_OUTPUT=$(ss -tuln | grep LISTEN)

echo '---SCAN_RESULT_START---'
echo "$RESULT_OUTPUT"
echo '---SCAN_RESULT_END---'
```

## 许可证

MIT License
