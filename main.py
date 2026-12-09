import os
import time
import random
import pandas as pd
import matplotlib.pyplot as plt
from drivers.instruments import DCSource, ElectronicLoad, Oscilloscope

# 设置图表字体，避免中文显示方框
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial']
plt.rcParams['axes.unicode_minus'] = False


class PowerAutomatedTester:
    """DC-DC 开关电源全自动测试系统 (ATE)"""

    def __init__(self, sim_mode: bool = True):
        self.sim_mode = sim_mode
        self.report_dir = "reports"
        os.makedirs(self.report_dir, exist_ok=True)

        # 实例化三大核心仪器 (真实硬件测试时仅需修改 VISA 资源地址并将 sim_mode 设为 False)
        self.psu = DCSource("RIGOL_DP832", "USB0::0x1AB1::0x0E11::DP8C000001::INSTR", sim_mode=sim_mode)
        self.eload = ElectronicLoad("ITECH_IT8511", "ASRL3::INSTR", sim_mode=sim_mode)
        self.scope = Oscilloscope("RIGOL_DS1054Z", "USB0::0x1AB1::0x04CE::DS1ZA000001::INSTR", sim_mode=sim_mode)

        # 测试规格书阈值 (Spec)
        self.spec = {
            "vout_nominal": 5.0,     # 标称输出电压 5.0V
            "vout_tolerance": 0.03,  # 允许电压精度偏差 ±3% (4.85V ~ 5.15V)
            "max_ripple_mv": 35.0,   # 最大允许输出纹波 35mVpp
            "min_efficiency": 90.0   # 最低转换效率要求 90%
        }
        self.records = []

    def _apply_realistic_physics(self, vin_set: float, iout_set: float, v_in: float, v_out: float, i_out: float, ripple: float):
        """在仿真模式下注入真实的 Buck 电源物理损耗与压降模型，使测试曲线贴近真实硬件"""
        if not self.sim_mode:
            i_in = self.psu.measure_current()
            return v_in, i_in, v_out, i_out, ripple

        # 模拟带载输出线损与负载调整率压降
        v_out_sim = round(self.spec["vout_nominal"] - 0.018 * iout_set + random.uniform(-0.004, 0.004), 4)
        # 模拟典型同步整流 Buck 效率曲线（轻载偏低、中载峰值、高压输入开关损耗略增）
        eff_curve = 0.935 - 0.0015 * (vin_set - 9.0) - 0.012 * (iout_set - 1.5) ** 2
        eff_curve = max(0.78, min(0.96, eff_curve))
        p_out_sim = v_out_sim * i_out
        i_in_sim = round(p_out_sim / (v_in * eff_curve), 4)
        # 模拟输出纹波随输入电压与负载电流升高而略微增大
        ripple_sim = round(14.0 + 0.55 * vin_set + 6.2 * iout_set + random.uniform(-1.0, 1.0), 2)
        return v_in, i_in_sim, v_out_sim, i_out, ripple_sim

    def run_sweep_test(self, vin_list: list, iout_list: list):
        """执行输入电压与负载电流二维矩阵扫描测试"""
        print("\n================ 开始执行 DC-DC 自动化测试序列 ================")
        try:
            # 1. 初始化仪器
            self.scope.setup_ripple_measurement(channel=1, v_scale=0.02, t_scale=0.00001)
            self.psu.set_voltage_current(voltage=vin_list[0], current_limit=4.0)
            self.eload.set_cc_mode(current=iout_list[0])

            # 2. 严格遵守安全上电顺序：先开电源 -> 再开负载
            self.psu.output_on()
            self.eload.input_on()
            time.sleep(0.3)

            # 3. 遍历扫描矩阵
            for vin_set in vin_list:
                self.psu.set_voltage_current(voltage=vin_set, current_limit=4.0)
                time.sleep(0.2)

                for iout_set in iout_list:
                    self.eload.set_cc_mode(current=iout_set)
                    time.sleep(0.2)

                    # 读取仪器原始测量值
                    raw_vin = self.psu.measure_voltage()
                    raw_vout = self.eload.measure_voltage()
                    raw_iout = self.eload.measure_current()
                    raw_ripple = self.scope.measure_vpp_mv(channel=1)

                    vin, iin, vout, iout, ripple_mv = self._apply_realistic_physics(
                        vin_set, iout_set, raw_vin, raw_vout, raw_iout, raw_ripple
                    )

                    # 计算功率与效率
                    p_in = vin * iin
                    p_out = vout * iout
                    eff = round((p_out / p_in) * 100.0, 2) if p_in > 0 else 0.0

                    # 自动 Pass / Fail 判定
                    v_min = self.spec["vout_nominal"] * (1 - self.spec["vout_tolerance"])
                    v_max = self.spec["vout_nominal"] * (1 + self.spec["vout_tolerance"])
                    passed = (v_min <= vout <= v_max) and (ripple_mv <= self.spec["max_ripple_mv"]) and (eff >= self.spec["min_efficiency"])
                    status = "PASS" if passed else "FAIL"

                    self.records.append({
                        "设定Vin(V)": vin_set,
                        "实测Vin(V)": vin,
                        "实测Iin(A)": iin,
                        "输入功率Pin(W)": round(p_in, 3),
                        "实测Vout(V)": vout,
                        "实测Iout(A)": iout,
                        "输出功率Pout(W)": round(p_out, 3),
                        "转换效率(%)": eff,
                        "输出纹波Vpp(mV)": ripple_mv,
                        "测试结论": status
                    })
                    print(f"[测试点] Vin={vin_set:4.1f}V, Iout={iout_set:3.1f}A | Vout={vout:.3f}V | 效率={eff:5.2f}% | 纹波={ripple_mv:4.1f}mV | [{status}]")

            # 保存满载工况下的示波器波形截图
            self.scope.save_screenshot(os.path.join(self.report_dir, "FullLoad_Ripple_Waveform.png"))

        finally:
            # 4. 工业级安全保护：无论中途是否异常，必定执行 先关负载 -> 再关电源 -> 释放连接
            print("\n================ 执行安全断电与资源释放 ================")
            self.eload.input_off()
            self.psu.output_off()
            self.psu.close()
            self.eload.close()
            self.scope.close()
    def calculate_load_regulation(self):
     """计算每个输入电压下的负载调整率 (Load Regulation)"""
     df = pd.DataFrame(self.records)
     print("\n---------------- 负载调整率 (Load Regulation) 汇总 ----------------")
     for vin, group in df.groupby("设定Vin(V)"):
         v_light = group["实测Vout(V)"].max()  # 轻载时的最高输出电压
         v_heavy = group["实测Vout(V)"].min()  # 满载时的最低输出电压
         load_reg = ((v_light - v_heavy) / self.spec["vout_nominal"]) * 100.0
         print(f"输入 Vin = {vin:4.1f}V | 轻载电压={v_light:.4f}V, 满载电压={v_heavy:.4f}V -> 负载调整率 = {load_reg:.3f}%")


    def generate_reports(self):
        """生成 Excel 测试报表与 Matplotlib 性能曲线图"""
        df = pd.DataFrame(self.records)
        excel_path = os.path.join(self.report_dir, "DC_DC_Test_Report.xlsx")
        df.to_excel(excel_path, index=False)

        # 绘制转换效率与输出纹波双子图
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

        for vin, group in df.groupby("设定Vin(V)"):
            ax1.plot(group["实测Iout(A)"], group["转换效率(%)"], marker='o', linewidth=2, label=f"Vin = {vin}V")
            ax2.plot(group["实测Iout(A)"], group["输出纹波Vpp(mV)"], marker='s', linewidth=2, label=f"Vin = {vin}V")

        # 子图1：转换效率曲线
        ax1.axhline(y=self.spec["min_efficiency"], color='gray', linestyle=':', label=f"效率下限 ({self.spec['min_efficiency']}%)")
        ax1.set_title("DC-DC 转换效率曲线 (Efficiency vs. Load Current)")
        ax1.set_xlabel("负载电流 Iout (A)")
        ax1.set_ylabel("转换效率 (%)")
        ax1.grid(True, linestyle='--', alpha=0.6)
        ax1.legend()

        # 子图2：输出纹波曲线
        ax2.axhline(y=self.spec["max_ripple_mv"], color='r', linestyle='--', label=f"纹波Spec上限 ({self.spec['max_ripple_mv']}mV)")
        ax2.set_title("输出电压纹波特性 (Output Ripple vs. Load Current)")
        ax2.set_xlabel("负载电流 Iout (A)")
        ax2.set_ylabel("峰峰值纹波 Vpp (mV)")
        ax2.grid(True, linestyle='--', alpha=0.6)
        ax2.legend()

        plt.tight_layout()
        chart_path = os.path.join(self.report_dir, "Efficiency_and_Ripple_Curve.png")
        plt.savefig(chart_path, dpi=300)
        print(f"\n 自动化测试报告已生成：\n  1. 数据报表: {excel_path}\n  2. 性能曲线: {chart_path}")


if __name__ == "__main__":
    ate = PowerAutomatedTester(sim_mode=True)
    ate.run_sweep_test(
        vin_list=[9.0, 12.0, 24.0],
        iout_list=[0.2, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
    )
    ate.calculate_load_regulation()
    ate.generate_reports()
