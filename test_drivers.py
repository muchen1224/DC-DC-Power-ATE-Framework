from drivers.instruments import DCSource, ElectronicLoad, Oscilloscope

# 开关：True 为无硬件仿真模式；以后接真仪器时改为 False 并填入实际 VISA 地址即可
SIM_MODE = True

psu = DCSource("RIGOL_DP832", "USB0::0x1AB1::0x0E11::DP8C000001::INSTR", sim_mode=SIM_MODE)
eload = ElectronicLoad("ITECH_IT8511", "ASRL3::INSTR", sim_mode=SIM_MODE)
scope = Oscilloscope("RIGOL_DS1054Z", "USB0::0x1AB1::0x04CE::DS1ZA000001::INSTR", sim_mode=SIM_MODE)

try:
    # 1. 配置示波器进入标准纹波测量状态
    scope.setup_ripple_measurement(channel=1, v_scale=0.02)

    # 2. 设置输入电源 12V / 限流 3A，电子负载拉载 1.5A
    psu.set_voltage_current(voltage=12.0, current_limit=3.0)
    eload.set_cc_mode(current=1.5)

    psu.output_on()
    eload.input_on()

    # 3. 采集数据与波形截图
    v_in = psu.measure_voltage()
    v_out = eload.measure_voltage()
    ripple = scope.measure_vpp_mv(channel=1)
    scope.save_screenshot("ripple_12V_1.5A.png")

    print(f"\n采集汇总 -> 输入: {v_in}V | 输出: {v_out}V | 纹波: {ripple}mVpp")

finally:
    # 无论是否出错，最后必定安全断电
    eload.input_off()
    psu.output_off()
    psu.close()
    eload.close()
    scope.close()
