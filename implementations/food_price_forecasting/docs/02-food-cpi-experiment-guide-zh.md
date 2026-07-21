# `02_food_cpi_experiment.ipynb` 零基础中文导读

本文解释：

[`implementations/food_price_forecasting/02_food_cpi_experiment.ipynb`](../02_food_cpi_experiment.ipynb)

目标读者：

- Python 零基础
- 预测 / forecasting 零基础
- 不熟悉 CPI、回测、CRPS、MAPE、LLM Process 的读者

读完后你应该能回答：

- 这个 notebook 想预测什么？
- CFPR 是什么？
- 每一段代码大概在做什么？
- 图里的 x 轴、y 轴、误差带是什么意思？
- 为什么 notebook 一直提醒 LLM 有“泄漏”风险？
- 哪些结果可以相信，哪些结果不能直接当成真实预测能力？

---

## 1. 这个 notebook 一句话说明

这个 notebook 在做一个 **加拿大食品 CPI 预测实验**。

它模仿 **Canada's Food Price Report (CFPR，加拿大食品价格报告)** 的问题：

> 如果现在是某一年 7 月，我们已经知道截至 7 月的食品 CPI 数据。  
> 我们能不能预测下一年 1 月到 12 月的食品 CPI？  
> 然后再算出：下一年全年平均食品价格指数，比今年全年平均高多少？

所以它不是在预测“明天苹果多少钱”，而是在预测统计意义上的 **食品 CPI 指数走势**。

---

## 2. 先理解几个关键词

### CPI 是什么？

`CPI` = `Consumer Price Index`，中文通常叫 **消费者价格指数**。

它不是商品的实际价格，而是一个指数。

如果某个 CPI 的基准是：

```text
2002 = 100
```

那么：

```text
CPI = 120
```

大概可以理解为：

> 相比 2002 年的价格水平，现在这个类别的价格水平高了约 20%。

在这个项目里，食品 CPI 有 9 个类别，例如：

- Overall Food，整体食品
- Meat，肉类
- Dairy products and eggs，奶制品和鸡蛋
- Vegetables，蔬菜
- Restaurants，餐厅食品

这些类别在代码里定义在：

```text
implementations/food_price_forecasting/data.py
```

变量名是：

```python
FOOD_CPI_SERIES
```

### CFPR 是什么？

`CFPR` = `Canada's Food Price Report`。

中文可以理解为：

> 加拿大食品价格报告。

它是一个每年发布的食品价格预测报告。这个 notebook 的标题里说：

```text
CFPR Replica Experiment
```

意思是：

> 模仿 CFPR 方法的实验。

这里的 `Replica` 不是说完全复制官方报告的全部内部方法，而是说这个 notebook 把任务形式做成类似 CFPR：

- 看加拿大食品 CPI
- 用某一年 7 月作为预测起点
- 预测下一年 1 月到 12 月
- 最后计算下一年平均同比涨幅

### Forecast 是什么？

`forecast` = 预测。

在这个 notebook 里，预测不是只给一个数字，而是预测未来 12 个月的 CPI 轨迹。

例如，假设预测起点是：

```text
2023-07-01
```

那么它要预测：

```text
2024-01
2024-02
2024-03
...
2024-12
```

这 12 个点。

### Backtest 是什么？

`backtest` = 回测。

意思是：

> 假装回到过去某个时间点，只给模型当时已经知道的数据，让它预测后来发生的事情。然后我们拿真实后来发生的结果来评分。

例子：

```text
假装现在是 2019-07-01
只允许模型看到 2019-07-01 以前的数据
让模型预测 2020 年 1 月到 12 月的食品 CPI
再用真实 2020 年 CPI 来检查模型预测得好不好
```

这个 notebook 可以选择三种回测范围：

| 配置 | 含义 |
|---|---|
| `mini_single` | 只预测 1 个类别，6 个起点，适合快速测试 |
| `mini_recent` | 预测 9 个类别，6 个较新的起点，默认配置 |
| `full` | 预测 9 个类别，16 个起点，完整 CFPR 风格回测 |

---

## 3. Notebook 的整体流程

这个 notebook 可以看成一条流水线：

```text
导入工具
  ↓
选择实验配置
  ↓
建立食品 CPI 数据服务
  ↓
画 CPI 历史走势
  ↓
读取 YAML 回测规格
  ↓
创建多个预测器
  ↓
运行回测并缓存结果
  ↓
画预测轨迹图
  ↓
计算 CFPR 风格的全年平均同比涨幅
  ↓
用 CRPS / MAPE 评分
  ↓
选出每个食品类别表现最好的 predictor
  ↓
解释为什么历史 LLM 分数不能直接等于真实预测能力
```

---

## 4. 第 1 节：Setup

Notebook 开头导入很多东西：

```python
from pathlib import Path
import matplotlib.pyplot as plt
import yaml
from dotenv import load_dotenv
```

你可以先这样理解：

| 代码 | 作用 |
|---|---|
| `Path` | 处理文件路径 |
| `matplotlib.pyplot` | 画图 |
| `yaml` | 读取 `.yaml` 配置文件 |
| `load_dotenv` | 读取 `.env` 环境变量文件 |

接着它导入项目自己的工具：

```python
from aieng.forecasting.evaluation import (
    MultiTargetBacktestSpec,
    cached_multi_backtest,
    describe_spec,
)
```

这几个名字可以先这样记：

| 名字 | 中文解释 |
|---|---|
| `MultiTargetBacktestSpec` | 多目标回测规格，也就是一张“考试卷” |
| `cached_multi_backtest` | 带缓存的回测执行器 |
| `describe_spec` | 把回测规格打印成人能读懂的文字 |

再导入预测方法：

```python
from aieng.forecasting.methods import DartsAutoARIMAPredictor, LastValuePredictor
```

| 名字 | 中文解释 |
|---|---|
| `LastValuePredictor` | 最后值 baseline，用最后一个已知值当未来预测 |
| `DartsAutoARIMAPredictor` | AutoARIMA 统计模型 baseline |

### 什么是 baseline？

`baseline` 可以理解为 **基础对照方法**。

它们不一定高级，但很重要。因为如果一个复杂方法连简单 baseline 都打不过，就说明复杂方法可能没有价值。

这个 notebook 里有两个 baseline：

1. `LastValuePredictor`
2. `DartsAutoARIMAPredictor`

### 路径变量

Notebook 设置了几个路径：

```python
STATCAN_CACHE = ROOT / "data" / "statcan"
PREDICTIONS_DIR = ROOT / "data" / "predictions"
SPECS_DIR = ROOT / "implementations" / "food_price_forecasting" / "specs"
REPORTS_DIR = ROOT / "data" / "reports" / "cfpr"
```

意思是：

| 变量 | 放什么 |
|---|---|
| `STATCAN_CACHE` | Statistics Canada CPI 数据缓存 |
| `PREDICTIONS_DIR` | 回测预测结果缓存 |
| `SPECS_DIR` | YAML 回测规格文件 |
| `REPORTS_DIR` | CFPR PDF 提取后的报告文本 |

### 建立数据服务

```python
svc = build_food_cpi_service(cache_dir=STATCAN_CACHE, reports_dir=REPORTS_DIR)
```

这里的 `svc` 可以理解成：

> 一个专门负责读取食品 CPI 数据和 CFPR 报告上下文的服务对象。

后面你会看到：

```python
svc.get_series(...)
```

意思就是：

> 请从数据服务里拿某条 CPI 时间序列。

---

## 5. 第 1.5 节：选择实验配置

代码：

```python
EXPERIMENT_CONFIG = "mini_recent"
```

这是整个 notebook 的开关。

它决定要跑多大的实验。

```python
_BACKTEST_SPEC_FILES = {
    "mini_single": "food_cpi_single_mini_backtest.yaml",
    "mini_recent": "food_cpi_recent_backtest.yaml",
    "full": "food_cpi_cfpr_backtest.yaml",
}
```

含义是：

| `EXPERIMENT_CONFIG` | 使用哪个 YAML 文件 |
|---|---|
| `"mini_single"` | `food_cpi_single_mini_backtest.yaml` |
| `"mini_recent"` | `food_cpi_recent_backtest.yaml` |
| `"full"` | `food_cpi_cfpr_backtest.yaml` |

零基础读者可以把 YAML 文件想象成一张考试说明：

```text
要预测哪些食品类别？
从哪一年开始测？
到哪一年结束？
每次预测未来几个月？
```

Notebook 默认是：

```python
EXPERIMENT_CONFIG = "mini_recent"
```

意思是：

> 跑一个不太慢、但覆盖 9 个食品类别的最近年份实验。

---

## 6. 第 2 节：Data exploration

代码：

```python
fig, _ = plot_food_cpi_small_multiples(svc)
plt.show()
```

这里画的是 9 个食品 CPI 类别的历史走势。

`plot_food_cpi_small_multiples` 的意思是：

> 画一组小图，每个小图对应一个食品 CPI 类别。

`fig, _ = ...` 里的 `_` 表示：

> 这个函数返回两个东西，但这里第二个我暂时不用。

图的作用：

- 看 9 个类别是否大致一起上升
- 看 2020 年之后是否有明显加速
- 看是否有某些类别特别波动

这一节还不是预测，只是先认识数据。

---

## 7. 第 3 节：The backtest spec

代码：

```python
with (SPECS_DIR / _BACKTEST_SPEC_FILE).open() as f:
    backtest_spec = MultiTargetBacktestSpec.model_validate(yaml.safe_load(f))
```

这段做三件事：

1. 找到 YAML 文件
2. 读取 YAML 内容
3. 把 YAML 内容变成 Python 里的 `backtest_spec` 对象

`backtest_spec` 可以理解为：

> 本次回测的完整任务说明书。

它里面包含：

- 预测哪些类别
- 从哪一年测到哪一年
- 每次预测的起点是什么
- 每次预测未来哪些月份

后面：

```python
print(describe_spec(backtest_spec, data_service=svc))
```

会把这张任务说明书打印出来。

### 什么叫 forecast origin？

`origin` = 预测起点。

例如：

```text
2019-07-01
2020-07-01
2021-07-01
```

每个 origin 的意思是：

> 假装现在就是这个日期。模型只能看这个日期之前的数据。

### 什么叫 horizon？

`horizon` = 预测步长。

这个项目用月度数据，所以 horizon 可以理解为“往后几个月”。

CFPR 风格任务从 7 月起点预测下一年 1 月到 12 月：

```text
7 月之后 6 个月  -> 下一年 1 月
7 月之后 7 个月  -> 下一年 2 月
...
7 月之后 17 个月 -> 下一年 12 月
```

所以 README 里会说：

```text
horizons 6-17
```

---

## 8. 第 4 节：Predictors

`predictor` = 预测器。

你可以把每个 predictor 想象成一个考生。所有考生拿同一张试卷，然后比较谁答得更好。

这个 notebook 里的 active predictors 有 6 个：

| 类别 | predictor | 简单解释 |
|---|---|---|
| baseline | `LastValuePredictor` | 未来每个月都预测成最后一个已知 CPI |
| baseline | `DartsAutoARIMAPredictor` | 传统时间序列模型 AutoARIMA |
| LLMP | sampled trajectory, Gemini lite | 让 LLM 多次抽样生成未来轨迹 |
| LLMP | sampled trajectory, Gemini advanced | 同样抽样，但用更强模型 |
| LLMP | quantile grid, Gemini advanced | 让 LLM 一次输出多个分位数 |
| LLMP + reports | quantile grid + CFPR reports | 让 LLM 读可见的 CFPR 报告文本后再预测 |

### LLMP 是什么？

`LLMP` = `LLM Process`。

可以理解为：

> 用大语言模型按固定流程输出结构化预测。

这里重点不是聊天，而是让 LLM 输出符合格式的预测结果，例如：

```text
某个月 CPI 的 5% 分位数
25% 分位数
50% 分位数
75% 分位数
95% 分位数
```

### sampled trajectory 是什么？

`SampledTrajectoryLLMPredictor` 会让 LLM 多次生成完整未来轨迹。

例如 `n_samples=3`：

```text
第 1 次：生成一条 12 个月预测路线
第 2 次：再生成一条 12 个月预测路线
第 3 次：再生成一条 12 个月预测路线
```

然后从这些样本里估计不确定性。

### quantile grid 是什么？

`QuantileGridLLMPredictor` 不让模型反复抽样，而是一次性要求它输出分位数。

例如对 2024 年 1 月，它可能输出：

```text
q05 = 160
q25 = 164
q50 = 167
q75 = 170
q95 = 175
```

其中：

- `q50` 接近中位预测
- `q05` 到 `q95` 是更宽的不确定区间
- 区间越宽，代表模型越不确定

### 为什么报告上下文只给 quantile grid？

CFPR 报告文本很长。

如果用 sampled trajectory，每抽样一次都要重新把长报告发给 LLM，成本很高。

而 quantile grid 每个 origin 只调用一次 LLM，所以报告文本只需要发送一次。

所以 notebook 选择：

```python
llmp_quantile_grid_reports = build_llmp_quantile_grid(
    model="gemini-3.5-flash",
    history_window=30,
    reasoning_effort=None,
    report_sources=["cfpr"],
)
```

这里：

```python
report_sources=["cfpr"]
```

意思是：

> 给这个预测器加入 CFPR 报告文本作为上下文。

---

## 9. 非常重要：什么是 leakage？

Notebook 反复提醒：

```text
leakage problem
```

中文可以叫 **信息泄漏**。

### 第一种泄漏：模型训练数据泄漏

这个 notebook 的历史回测起点包括很多过去年份，例如：

```text
2019
2020
2021
2022
2023
2024
```

但现代 LLM 的训练数据可能已经包含了这些年份之后的经济新闻、报告、网页或统计结果。

所以当你让 LLM “预测 2020 年食品 CPI” 时，它可能不是在真正预测，而是在模型参数里“记得”后来发生过什么。

这对回测不公平。

传统模型如 ARIMA 只看你给它的数字数据。它不知道未来。

LLM 可能在训练阶段已经见过未来。

### 第二种泄漏：CFPR 报告本身

报告版本的 predictor 会读 CFPR 报告。

但历史报告可能本来就是对相关年份食品价格的叙述或预测。

所以如果你在历史回测中给模型 CFPR 报告，它可能读到了非常接近答案的信息。

Notebook 说这种结果只能看作：

```text
upper bound
```

中文可以理解为：

> 理想上限，不是真实未来预测能力。

### 所以 LLM 分数能说明什么？

能说明：

- pipeline 能跑通
- LLM 能输出结构化结果
- 代码能计算分位数、图、CRPS、MAPE
- 在历史数据上，它可能达到一个很强的上限表现

不能说明：

- LLM 面对真正未知的未来一定预测得准
- LLM 一定比 ARIMA 更有真实预测能力

真正公平的测试需要：

> 今天做预测，等未来真实数据发布后再评分。

这叫 prospective / live evaluation。

---

## 10. 第 5 节：Backtest cached on disk

核心代码：

```python
results_by_predictor: dict[str, dict[str, object]] = {}

for predictor in all_predictors:
    print(f"Running {predictor.predictor_id} ...", flush=True)
    results_by_predictor[predictor.predictor_id] = cached_multi_backtest(
        predictor=predictor,
        spec=backtest_spec,
        data_service=svc,
        store_dir=PREDICTIONS_DIR,
    )
```

这段是整个 notebook 的主要运行部分。

逐句解释：

```python
results_by_predictor = {}
```

创建一个空字典，用来保存每个 predictor 的回测结果。

```python
for predictor in all_predictors:
```

逐个拿出 predictor。

如果 `all_predictors` 有 6 个预测器，这个循环就会跑 6 次。

```python
cached_multi_backtest(...)
```

执行回测，但带缓存。

### 什么是缓存？

`cache` = 缓存。

意思是：

> 如果某个 predictor 的某个任务之前已经跑过，并且结果已经保存到磁盘，下次就直接读取保存结果，不重新调用模型。

保存位置：

```text
data/predictions/
```

这样做很重要，因为 LLM 调用可能：

- 慢
- 花钱
- 可能失败

缓存可以避免重复运行。

### 输出里的 mean CRPS 是什么？

代码：

```python
print(f"  {task_id:42s}  mean CRPS = {result.mean_score:.4f}  ({len(result.predictions)} preds)")
```

每个任务会打印：

- `task_id`：任务名称
- `mean CRPS`：平均 CRPS 分数
- `preds`：预测点数量

先简单记：

> CRPS 越低越好。

后面会详细解释。

---

## 11. 第 6 节：Trajectories - focal series

代码：

```python
FOCAL_TASK = backtest_spec.tasks[0].task_id
FOCAL_SERIES = backtest_spec.tasks[0].target_series_id
```

这里选择第一个任务作为重点展示对象。

如果当前 YAML 的第一个任务是整体食品 CPI，那么图就展示整体食品 CPI。

接着：

```python
fig, _ = plot_recent_forecast_trajectories(...)
plt.show()
```

这会画 **trajectory fan**。

### trajectory 是什么？

`trajectory` = 轨迹。

这里指未来 12 个月 CPI 的预测路线。

例如：

```text
2024-01: 160
2024-02: 161
2024-03: 162
...
2024-12: 168
```

这就是一条轨迹。

### fan 是什么？

`fan` = 扇形图 / 扇形不确定区间。

预测不是只有一条线，而是一组区间：

- 中位数预测线
- 50% 区间
- 90% 区间

图里通常：

- 黑色实线：历史真实 CPI
- 黑色虚线：未来实际发生的 CPI
- 彩色线：模型预测中位数
- 彩色阴影：模型预测区间

### x 轴和 y 轴是什么？

在这类轨迹图中：

```text
x 轴 = 时间，通常是月份
y 轴 = CPI 指数值
```

例如图上一个点：

```text
x = 2024-03
y = 165
```

意思是：

> 2024 年 3 月，该食品类别 CPI 指数是 165 左右。

---

## 12. 第 7 节：Avg/avg YoY - food CPI categories

这是最接近 CFPR headline 的部分。

标题里的：

```text
Avg/avg YoY
```

可以拆成：

| 词 | 含义 |
|---|---|
| `avg/avg` | 平均对平均 |
| `YoY` | year-over-year，同比，也就是和上一年比 |

### 普通 YoY 和 avg/avg YoY 的区别

你之前看的 Section 3 小图里：

```python
df["yoy_pct"] = df["value"].pct_change(12) * 100
```

这是月度 YoY：

```text
2024 年 1 月 vs 2023 年 1 月
2024 年 2 月 vs 2023 年 2 月
```

但这里的 CFPR headline 不是看单个月，而是看全年平均。

公式是：

```text
avg/avg YoY = 下一年 12 个月 CPI 平均值 / 当前年 12 个月 CPI 平均值 - 1
```

例子：

```text
2024 年 12 个月 CPI 平均 = 168
2023 年 12 个月 CPI 平均 = 160

avg/avg YoY = 168 / 160 - 1 = 0.05 = 5%
```

意思是：

> 2024 年全年平均食品 CPI 比 2023 年全年平均高 5%。

### 代码在做什么？

```python
yoy_by_predictor_by_task = {}
task_to_category = {task.task_id: task.target_series_id for task in backtest_spec.tasks}
```

创建两个容器：

- 一个保存每个 predictor、每个任务的 YoY 结果
- 一个把任务 ID 映射到食品类别 ID

然后：

```python
for pid, task_results in results_by_predictor.items():
    yoy_by_predictor_by_task[pid] = {}
    for task_id, result in task_results.items():
        actual_df = svc.get_series(result.spec.task.target_series_id, as_of=_as_of)
        yoy_by_predictor_by_task[pid][task_id] = compute_avgyoy(result, actual_df)
```

意思是：

> 对每个 predictor、每个食品类别，拿预测结果和真实 CPI 数据，计算 CFPR 风格的全年平均同比涨幅。

最后：

```python
plot_avgyoy_grid(...)
```

把这些结果画成网格图。

---

## 13. 第 8 节：Model selection

`model selection` = 模型选择。

这一节问：

> 对每个食品 CPI 类别，哪个 predictor 分数最好？

Notebook 使用两个指标：

1. `CRPS`
2. `MAPE`

---

## 14. CRPS 是什么？

`CRPS` = `Continuous Ranked Probability Score`。

这是概率预测常用评分。

零基础版本可以这样理解：

> CRPS 同时惩罚“预测中心错了”和“预测不确定性给得不好”。

如果一个模型说：

```text
我预测 CPI 大概是 160 到 170
```

真实结果是：

```text
165
```

这很好，因为真实值落在预测区间中间。

如果真实结果是：

```text
190
```

就很差，因为模型完全没覆盖到。

如果模型总是给特别宽的区间：

```text
我预测 CPI 在 0 到 1000 之间
```

虽然真实值肯定在里面，但这不是有用预测。CRPS 也会惩罚这种“太宽、没信息量”的预测。

所以 CRPS 关注两件事：

- 准不准
- 不确定区间是否合理

在这个 notebook 里：

```text
CRPS 越低越好
```

代码：

```python
crps_board = summarize_crps(results_by_predictor)
print(crps_board.to_string())
```

会输出一个表：

- 行：食品类别
- 列：predictor
- 数字：平均 CRPS

---

## 15. MAPE 是什么？

`MAPE` = `Mean Absolute Percentage Error`。

中文可以叫：

> 平均绝对百分比误差。

公式直觉：

```text
预测值和真实值差多少百分比？
```

例子：

```text
真实 CPI = 200
预测 CPI = 190
误差 = 10
百分比误差 = 10 / 200 = 5%
```

MAPE 只看一个中心预测，通常是中位数预测。

所以 notebook 说：

```text
CRPS is the primary selection metric
MAPE is a sanity check
```

中文意思：

> CRPS 是主要指标，MAPE 是辅助检查。

代码：

```python
mape_df = compute_mape(results_by_predictor, data_service=svc)
print(mape_df.to_string())
```

打印 MAPE 表。

然后：

```python
ape_long = compute_ape_long(results_by_predictor, data_service=svc)
fig, _ = plot_mape_by_category(...)
plt.show()
```

画每个类别的误差分布图。

---

## 16. 第 9 节：Headline table

这一节做最终汇总。

代码：

```python
best_pid_by_task = crps_board.drop(index="MEAN").idxmin(axis=1).to_dict()
```

意思是：

> 对每个食品类别，找 CRPS 最低的 predictor。

注意：

```text
CRPS 越低越好
```

所以用：

```python
idxmin()
```

`min` 是 minimum，最小值。

然后：

```python
for task_id, pid in best_pid_by_task.items():
    category = CATEGORY_LABELS.get(task_to_category[task_id], task_id)
    print(f"  {category:<40s} {pid}")
```

打印：

```text
某个食品类别 -> 表现最好的 predictor
```

接着它建立一个 `rows` 列表，最后变成表格：

```python
headline = pd.DataFrame(rows).set_index("category")
print(headline.to_string())
```

这个 headline table 包括：

| 列 | 含义 |
|---|---|
| `category` | 食品类别 |
| `best_predictor` | 该类别 CRPS 最低的 predictor |
| `median_yoy_%` | 预测的平均 YoY 中位数 |
| `q05_%` | 较悲观 / 低位预测 |
| `q25_%` | 25% 分位数 |
| `q75_%` | 75% 分位数 |
| `q95_%` | 较高位预测 |
| `actual_yoy_%` | 真实发生的 YoY |

### q05、q25、q75、q95 怎么读？

这些是分位数。

可以这样理解：

```text
q05：很低但仍可能的结果
q25：偏低结果
q50 / median：中间预测
q75：偏高结果
q95：很高但仍可能的结果
```

如果：

```text
q05 = 2%
median = 5%
q95 = 9%
```

可以读成：

> 模型认为食品 CPI 年均涨幅大概在 5% 附近；比较宽的可能范围大约是 2% 到 9%。

---

## 17. 第 10 节：What next

最后一节不是代码，而是解释实验局限。

核心意思：

> 这个 notebook 证明了 LLMP 预测 pipeline 可以工作，但不能证明 LLM 在真实未来预测中一定有效。

原因还是 leakage。

传统方法：

```text
Last Value / ARIMA
```

只看历史数字。

LLM：

```text
可能在训练数据里见过历史结果
```

所以在 2009 到 2024 的历史回测上，LLM 分数可能偏乐观。

真正公平的评估应该是：

1. 今天锁定任务
2. 今天生成预测
3. 等未来真实数据发布
4. 再评分

这叫：

```text
live evaluation
prospective evaluation
```

中文可以理解为：

> 面向未来的真实评估。

---

## 18. 关键 Python 语法解释

### `for predictor in all_predictors`

```python
for predictor in all_predictors:
```

意思是：

> 从 `all_predictors` 这个列表里，一个一个拿出 predictor 来运行。

如果列表是：

```python
all_predictors = [lv, arima, llmp]
```

循环会做：

```text
第 1 次 predictor = lv
第 2 次 predictor = arima
第 3 次 predictor = llmp
```

### 字典 `{}` 是什么？

```python
results_by_predictor = {}
```

`{}` 是字典，英文叫 dictionary。

它像一个查找表：

```text
key -> value
```

在这个 notebook 里：

```text
predictor_id -> 这个 predictor 的回测结果
```

### `dict[str, dict[str, object]]` 是什么？

```python
results_by_predictor: dict[str, dict[str, object]] = {}
```

冒号后面是类型提示。

它不是必须运行逻辑，只是告诉读代码的人：

> 这个变量大概会是一个字典，第一层 key 是字符串，value 又是另一个字典。

零基础时可以先不纠结这个语法。

### `.items()` 是什么？

```python
for pid, task_results in results_by_predictor.items():
```

如果字典是：

```python
{
    "ARIMA": result1,
    "LastValue": result2,
}
```

`.items()` 会一对一对拿出来：

```text
pid = "ARIMA", task_results = result1
pid = "LastValue", task_results = result2
```

### `f"..."` 是什么？

```python
print(f"Running {predictor.predictor_id} ...")
```

这是 Python 的 f-string。

意思是：

> 把变量值插进字符串里。

如果：

```python
predictor.predictor_id = "ARIMA"
```

打印结果就是：

```text
Running ARIMA ...
```

---

## 19. 如何阅读这个 notebook 的输出

### 如果你看到 CPI 历史小图

看：

- 每个类别是不是都上升
- 哪些类别涨得更快
- 2020 年之后有没有明显斜率变化

### 如果你看到 trajectory fan

看：

- 彩色预测线是否接近黑色真实线
- 阴影区间是否覆盖真实结果
- 区间是否太宽或太窄

### 如果你看到 avg/avg YoY grid

看：

- 每个 predictor 对全年平均涨幅的预测
- 是否抓住 2022 附近食品价格快速上涨
- 是否系统性低估或高估

### 如果你看到 CRPS 表

看：

- 每行哪个数字最低
- `MEAN` 行代表 across-category 平均
- 但选择模型时更应该看每个类别自己的表现

### 如果你看到 MAPE 图

看：

- 误差是否集中在低位
- 是否有很多离群点
- 某些类别是否特别难预测

---

## 20. 初学者最容易误解的点

### 误解 1：LLM 分数好，就代表它真的会预测未来

不一定。

这个 notebook 的历史年份可能已经进入 LLM 训练材料，所以 LLM 可能带着“未来记忆”答题。

### 误解 2：CFPR report-grounded predictor 最真实

不一定。

历史 CFPR 报告可能包含接近答案的叙述，因此这是一个 wiring demonstration，也就是：

> 证明报告文本可以接入预测 pipeline。

不是证明它在真实未来任务里一定更强。

### 误解 3：MAPE 是唯一重要指标

不是。

MAPE 只看中心预测误差。

这个项目更重视 CRPS，因为预测器输出的是概率分布，而不是单点答案。

### 误解 4：预测的是商品价格

不是。

预测的是 CPI 指数，不是具体商品价格。

---

## 21. 建议阅读顺序

如果你是零基础，建议这样读：

1. 先读本文件，理解 notebook 大意。
2. 再打开 `01_food_data_exploration.ipynb`，看食品 CPI 数据长什么样。
3. 回到 `02_food_cpi_experiment.ipynb`，只运行到 Data exploration 和 spec 描述。
4. 理解 `EXPERIMENT_CONFIG = "mini_single"` 后，再跑一个小实验。
5. 看 CRPS / MAPE 表，不要急着解释 LLM 胜负。
6. 最后再看 report-grounded LLMP 和 leakage 说明。

如果机器或 API 配置还没准备好，不建议一开始就跑完整 `full`。

---

## 22. 最短总结

这个 notebook 做的是：

```text
用多个 predictor 模仿 CFPR 的食品 CPI 预测任务，
在历史年份做回测，
比较 baseline、ARIMA、LLM Process、带 CFPR 报告上下文的 LLM Process，
并用 CRPS / MAPE / avg-over-avg YoY 图表解释结果。
```

最重要的判断是：

```text
它证明 pipeline 能工作；
它不能单独证明 LLM 拥有真实未来预测能力。
```

真正的预测能力，需要在未来尚未发生的任务上做 live evaluation。
