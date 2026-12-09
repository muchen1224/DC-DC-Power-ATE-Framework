import time
from drivers.base import BaseInstrument


class DCSource(BaseInstrument):
    """程控直流稳压电源驱动 (兼容 RIGOL DP832 / Keysight E3631A 等标准 SCPI 电源)"""

    def reset(self):
        self.write("*RST")
        time.sleep(0.5)

    def set_voltage_current(self, voltage: float, current_limit: float, channel: int = 1):
        """设置输出电压与过流保护点(OCP)"""
        self.write(f":INST CH{channel}")
        self.write(f":VOLT {voltage:.3f}")
        self.write(f":CURR {current_limit:.3f}")

    def output_on(self, channel: int = 1):
        self.write(f":OUTP CH{channel},ON")

    def output_off(self, channel: int = 1):
        self.write(f":OUTP CH{channel},OFF")

    def measure_voltage(self, channel: int = 1) -> float:
        return float(self.query(f":MEAS:VOLT? CH{channel}"))

    def measure_current(self, channel: int = 1) -> float:
        return float(self.query(f":MEAS:CURR? CH{channel}"))


class ElectronicLoad(BaseInstrument):
    """程控电子负载驱动 (兼容 ITECH IT8511 / RIGOL DL3021 等)"""

    def reset(self):
        self.write("*RST")
        time.sleep(0.5)

    def set_cc_mode(self, current: float):
        """设置为恒流(CC)模式并设定拉载电流"""
        self.write(":FUNC CURR")
        self.write(f":CURR {current:.3f}")

    def input_on(self):
        self.write(":INP ON")

    def input_off(self):
        self.write(":INP OFF")

    def measure_voltage(self) -> float:
        return float(self.query(":MEAS:VOLT?"))

    def measure_current(self) -> float:
        return float(self.query(":MEAS:CURR?"))


class Oscilloscope(BaseInstrument):
    """数字示波器驱动 (兼容 RIGOL DS1054Z / DHO800 / SIGLENT SDS1000X 系列)"""

    def setup_ripple_measurement(self, channel: int = 1, v_scale: float = 0.02, t_scale: float = 0.00001):
        """
        电源纹波测试标准配置：
        1. 交流耦合 (AC Coupling) 滤除直流偏置
        2. 开启 20MHz 带宽限制 (Bandwidth Limit) 抑制高频开关毛刺
        3. 设置垂直刻度 (默认 20mV/div) 与时基 (默认 10us/div)
        """
        self.write(f":CHAN{channel}:DISP ON")
        self.write(f":CHAN{channel}:COUP AC")
        self.write(f":CHAN{channel}:BWL 20M")
        self.write(f":CHAN{channel}:SCAL {v_scale}")
        self.write(f":TIM:MAIN:SCAL {t_scale}")
        time.sleep(0.3)

    def measure_vpp_mv(self, channel: int = 1) -> float:
        """读取峰峰值电压 Vpp 并转换为毫伏 (mV)"""
        vpp_v = float(self.query(f":MEAS:VPP? CHAN{channel}"))
        return round(vpp_v * 1000.0, 2)

    def save_screenshot(self, filepath: str):
        """抓取示波器当前波形屏幕截图保存至本地 PC (真实硬件有效)"""
        if self.sim_mode:
            print(f"  [SIM -> {self.name}] 模拟保存示波器波形截图至: {filepath}")
            return
        self.write(":DISP:DATA? ON,OFF,PNG")
        raw_data = self.inst.read_raw()
        # 去除 IEEE 488.2 二进制数据头 (#9000xxxxxx)
        header_len = 2 + int(chr(raw_data[1]))
        img_bytes = raw_data[header_len:]
        with open(filepath, "wb") as f:
            f.write(img_bytes)
        print(f"[{self.name}] 示波器截图已保存: {filepath}")
