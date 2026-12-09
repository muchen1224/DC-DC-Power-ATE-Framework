# DC-DC Power Automated Test Equipment (ATE) Framework

基于 **Python + PyVISA (SCPI)** 的开关电源（DC-DC）自动化测试框架，用于自动完成多输入电压、多负载工况下的**转换效率扫描、线性/负载调整率评估、输出纹波（Ripple）测量及自动化报表生成**。

## 核心特性 (Key Features)
* **硬件抽象与仿真双模式 (`Sim / Hardware Mode`)**：底层通信与仪器 SCPI 指令解耦，支持无硬件环境下本地物理模型仿真调试；连接实机时仅需切换 `sim_mode=False` 并填入 VISA 地址即可无缝驱动仪器。
* **标准 SCPI 仪器驱动封装**：
  * **程控直流电源**（兼容 RIGOL DP832 / Keysight E3631A）：自动设置输出电压与过流保护点（OCP）。
  * **程控电子负载**（兼容 ITECH IT8511 / RIGOL DL3021）：支持恒流（CC）步进扫描。
  * **数字示波器**（兼容 RIGOL DS1054Z / DHO800 / SIGLENT SDS1000X）：自动配置**交流耦合（AC Coupling）+ 20MHz 带宽限制**测量纹波，支持 IEEE 488.2 二进制波形截图抓取。
* **工业级安全保护机制**：严格遵循 `先开电源 -> 再开负载` 上电时序与 `先关负载 -> 再关电源` 下电时序，并通过 `try...finally` 异常捕获确保程序崩溃时强制安全断电。
* **自动化测试报告与可视化**：自动执行 `Pass / Fail` 指标判定，一键导出 `Excel` 详细测试数据及高清效率/纹波对比曲线图。

## 自动化测试结果示例 (Test Results)
运行 `python main.py` 后自动生成的性能评估曲线：

![Efficiency and Ripple Curve](reports/Efficiency_and_Ripple_Curve.png)

## 快速开始 (Quick Start)
```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 运行自动化测试（默认开启仿真模式，连接真实仪器请在 main.py 中修改 sim_mode=False）
python main.py
```
# Tested on Python 3.11