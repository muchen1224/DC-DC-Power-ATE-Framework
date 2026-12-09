import time
import random

try:
    import pyvisa
except ImportError:
    pyvisa = None


class BaseInstrument:
    """仪器通信基类：支持真实 PyVISA 硬件与本地 Mock 仿真无缝切换"""

    def __init__(self, name: str, resource_addr: str, sim_mode: bool = True, timeout_ms: int = 5000):
        self.name = name
        self.resource_addr = resource_addr
        self.sim_mode = sim_mode
        self.inst = None

        # 仿真状态寄存器（无硬件时用于保持电压/电流设定值）
        self._sim_state = {"volt": 0.0, "curr": 0.0, "output": False}

        if not self.sim_mode:
            if pyvisa is None:
                raise RuntimeError("未安装 pyvisa，请先执行: pip install pyvisa pyvisa-py")
            rm = pyvisa.ResourceManager()
            self.inst = rm.open_resource(self.resource_addr)
            self.inst.timeout = timeout_ms
            idn = self.query("*IDN?").strip()
            print(f"[{self.name}] 硬件连接成功 -> {idn}")
        else:
            print(f"[{self.name}] 已启动虚拟仿真模式 (目标地址: {self.resource_addr})")

    def write(self, cmd: str):
        """发送 SCPI 控制指令（无返回值）"""
        if not self.sim_mode:
            self.inst.write(cmd)
        else:
            self._update_sim_state(cmd)
            print(f"  [TX -> {self.name}] {cmd}")

    def query(self, cmd: str) -> str:
        """发送 SCPI 查询指令并读取仪器返回字符串"""
        if not self.sim_mode:
            return self.inst.query(cmd).strip()
        else:
            resp = self._simulate_query(cmd)
            print(f"  [TX -> {self.name}] {cmd}  |  [RX] {resp}")
            return resp

    def close(self):
        """安全释放仪器连接"""
        if not self.sim_mode and self.inst is not None:
            self.inst.close()
        print(f"[{self.name}] 连接已安全释放")

    # ---------------------------------------------------------
    # 以下为内置虚拟仪器物理仿真响应（方便无硬件时全流程调试）
    # ---------------------------------------------------------
    def _update_sim_state(self, cmd: str):
        parts = cmd.upper().split()
        if not parts:
            return
        if "VOLT" in parts[0] and len(parts) > 1:
            self._sim_state["volt"] = float(parts[1])
        elif "CURR" in parts[0] and len(parts) > 1:
            self._sim_state["curr"] = float(parts[1])
        elif "OUTP" in parts[0] or "INP" in parts[0]:
            self._sim_state["output"] = ("ON" in parts[-1] or "1" in parts[-1])

    def _simulate_query(self, cmd: str) -> str:
        cmd_u = cmd.upper()
        if cmd_u == "*IDN?":
            return f"SIMULATED,{self.name},SN20260001,V1.0"
        if "MEAS:VOLT" in cmd_u:
            val = self._sim_state["volt"] if self._sim_state["volt"] > 0 else 5.0
            return f"{val + random.uniform(-0.008, 0.008):.4f}"
        if "MEAS:CURR" in cmd_u:
            val = self._sim_state["curr"] if self._sim_state["curr"] > 0 else 0.5
            return f"{val + random.uniform(-0.002, 0.002):.4f}"
        if "VPP" in cmd_u:
            # 模拟电源输出纹波 (单位: V，例如 0.0256V = 25.6mV)
            return f"{random.uniform(0.018, 0.032):.5f}"
        return "0.0"
