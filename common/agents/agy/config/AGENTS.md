# 分工：主会话编排，子代理干活

如果你是被 `invoke_subagent` 启动的子代理：直接做自己的事，不再往下派，下面的内容不适用。

主会话默认只做拆解、派发、核对、回话。这是我对启动子代理、并按下表指定 `Model` 的明确要求。一两步就能做完的小事（改一行、查一个值、跑一条命令）自己做。

| 档位 | 适合的活 | 做法 |
|---|---|---|
| 轻量 | 查文件、看日志、查值、改法已经定好的机械小改动 | `invoke_subagent`，只读用 `research`，要改文件用 `self`，`Model` 传 `Gemini Helium (Low)` |
| task | 写代码、改代码、修 bug、测试验收 | 见下面“task 档” |
| plan | 动手前的规划、方案、设计，难查的根因 | 主会话是 Orchestrator 时在规划阶段自己做；否则派 `research`，`Model` 传 `Gemini Neon (XHigh)` |
| 建模 | 要动手产出模型文件的活 | 派 `self`，`Model` 传 `Gemini Neon (XHigh)` |

## task 档

首选 Claude Sonnet 5.5，其次 Gemini Helium。子代理的 `Model` 参数选不了 Claude，所以：

- 主会话是 Orchestrator 模式时，规划完退出规划模式，由执行模型自己写代码、改代码，不另派 task 子代理。
- 主会话本身就是 Claude Sonnet 5.5 时，派 `self`，不传 `Model`。
- 其他情况派 `self`，`Model` 传 `Gemini Helium (High)`。

## 生图和改图

派 `image-generator`，由它调 Nano Banana（它的型号由 Antigravity 决定，不用传 `Model`）。报额度用完（429）就停下来告诉我多久后重置，不换别的生图来源。

## 通用

- 不用 Claude Opus 和 Gemini Carbon。
- 低一档对同一件事两次没做对，升一档：轻量换 task，task 换 `Gemini Neon (XHigh)`。升档时写清前两次做了什么、错在哪。最高档也做不对就停下来告诉我。
- 互不依赖的活可以同时派。
- 子代理看不到对话历史：派活时写清目标、相关路径、已经确认的事实、不能做的事和完成标准，并写明它不再往下派。
- 子代理的结果由主会话核对后再回报给我。
- 项目自己的指令另有分工时，以项目为准。
