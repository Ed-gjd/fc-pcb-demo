#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fc-pcb-demo 网表生成器 + 门1-3/5 自检 (阶段一步骤5)
门1 网表健全性  门2 pinmap双源diff  门3 供电规则  门5 功耗预算
门4(DRC)在阶段二。用法: python fc.py gen|check
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))

# ============ 源1: KiCad官方符号 STM32F405RGTx LQFP64 (机械提取, 见 f405_kicad_pins.json) ============
F405_LQFP64 = {
    1:'VBAT', 2:'PC13', 3:'PC14', 4:'PC15', 5:'PH0', 6:'PH1', 7:'NRST', 8:'PC0',
    9:'PC1', 10:'PC2', 11:'PC3', 12:'VSSA', 13:'VDDA', 14:'PA0', 15:'PA1', 16:'PA2',
    17:'PA3', 18:'VSS', 19:'VDD', 20:'PA4', 21:'PA5', 22:'PA6', 23:'PA7', 24:'PC4',
    25:'PC5', 26:'PB0', 27:'PB1', 28:'PB2', 29:'PB10', 30:'PB11', 31:'VCAP_1', 32:'VDD',
    33:'PB12', 34:'PB13', 35:'PB14', 36:'PB15', 37:'PC6', 38:'PC7', 39:'PC8', 40:'PC9',
    41:'PA8', 42:'PA9', 43:'PA10', 44:'PA11', 45:'PA12', 46:'PA13', 47:'VCAP_2', 48:'VDD',
    49:'PA14', 50:'PA15', 51:'PC10', 52:'PC11', 53:'PC12', 54:'PD2', 55:'PB3', 56:'PB4',
    57:'PB5', 58:'PB6', 59:'PB7', 60:'BOOT0', 61:'PB8', 62:'PB9', 63:'VSS', 64:'VDD',
}

# ============ MCU 网络分配 (名称→网络; 未列出=NC) ============
MCU_NETS = {
    'VBAT':'+3V3','VDD':'+3V3','VSS':'GND','VDDA':'VDDA','VSSA':'GND',
    'PH0':'XTAL1','PH1':'XTAL2','NRST':'NRST','BOOT0':'BOOT0',
    'PA4':'ICM_CS','PA5':'SPI1_SCK','PA6':'SPI1_MISO','PA7':'SPI1_MOSI','PC3':'IMU_INT',
    'PB6':'I2C_SCL','PB7':'I2C_SDA',
    'PB12':'FL_CS','PB13':'SPI2_SCK','PB14':'SPI2_MISO','PB15':'SPI2_MOSI',
    'PC6':'M1','PC7':'M2','PC8':'M3','PC9':'M4',
    'PA9':'UART1_TX','PA10':'UART1_RX','PA2':'UART2_TX','PA3':'UART2_RX',
    'PC10':'UART3_TX','PC11':'UART3_RX',
    'PA11':'USB_DM','PA12':'USB_DP','PA13':'SWDIO','PA14':'SWCLK','PA15':'LED_DO',
    'PC13':'BEEP','PC5':'VBAT_SENSE','PC4':'CUR_SENSE',
    'VCAP_1':'VCAP1','VCAP_2':'VCAP2',
}

# ============ R/C 快捷构造 ============
def C(ref, val, net_a, net_b, fp='Capacitor_SMD:C_0603_1608Metric'):
    return dict(ref=ref, value=val, fp=fp, pads={'1':net_a, '2':net_b})
def R(ref, val, net_a, net_b, fp='Resistor_SMD:R_0603_1608Metric'):
    return dict(ref=ref, value=val, fp=fp, pads={'1':net_a, '2':net_b})
def HDR(ref, n, nets, fp=None):
    fp = fp or f'Connector_PinHeader_2.54mm:PinHeader_1x{n:02d}_P2.54mm_Vertical'
    return dict(ref=ref, value=f'Conn_{n:02d}x01', fp=fp,
                pads={str(i+1):nets[i] for i in range(n)})
def PAD(ref, net, d='TestPoint:TestPoint_Pad_D2.0mm'):
    return dict(ref=ref, value='PAD', fp=fp_d(d), pads={'1':net})
def fp_d(s): return s
def TP(ref, net, d=2.0):
    return dict(ref=ref, value='TP', fp=f'TestPoint:TestPoint_Pad_D{d:.1f}mm', pads={'1':net})

# ============ 元件表 ============
def build_parts():
    P = []
    mcu_pads = {str(no): MCU_NETS.get(name, '') for no, name in F405_LQFP64.items()}
    P.append(dict(ref='U1', value='STM32F405RGT6', fp='Package_QFP:LQFP-64_10x10mm_P0.5mm',
                  pads=mcu_pads, mcu=True))
    # ---- ICM-42688-P (DS-000347 p19, 14脚) ----
    P.append(dict(ref='U2', value='ICM-42688-P', fp='Package_LGA:Bosch_LGA-14_3x2.5mm_P0.5mm', pads={
        '1':'SPI1_MISO', '2':'GND', '3':'GND', '4':'IMU_INT', '5':'+3V3', '6':'GND',
        '7':'GND', '8':'+3V3', '9':'GND', '10':'GND', '11':'GND', '12':'ICM_CS',
        '13':'SPI1_SCK', '14':'SPI1_MOSI'}))
    # ---- BMP390 (BST-DS002 p46, 10脚, I2C strapping) ----
    P.append(dict(ref='U3', value='BMP390', fp='fc-libs:Bosch_LGA-10_2x2mm_P0.5mm_BMP390', pads={
        '1':'+3V3', '2':'I2C_SCL', '3':'GND', '4':'I2C_SDA', '5':'GND',
        '6':'+3V3', '7':'', '8':'GND', '9':'GND', '10':'+3V3'}))
    # ---- W25Q128 flash ----
    P.append(dict(ref='U4', value='W25Q128JVSIQ', fp='Package_SO:SOIC-8_3.9x4.9mm_P1.27mm', pads={
        '1':'FL_CS', '2':'SPI2_MISO', '3':'+3V3', '4':'GND',
        '5':'SPI2_MOSI', '6':'SPI2_SCK', '7':'+3V3', '8':'+3V3'}))
    # ---- AMS1117-3.3 ----
    P.append(dict(ref='U5', value='AMS1117-3.3', fp='Package_TO_SOT_SMD:SOT-223-3_TabPin2', pads={
        '1':'GND', '2':'+3V3', '3':'+5V'}))
    # ---- USB ESD (官方符号 USBLC6-2P6: 1/6=D+对 3/4=D-对 2=GND 5=VBUS) ----
    P.append(dict(ref='U6', value='USBLC6-2SC6', fp='Package_TO_SOT_SMD:SOT-23-6', pads={
        '1':'USB_DP_M', '2':'GND', '3':'USB_DM_M', '4':'USB_DM', '5':'+5V', '6':'USB_DP'}))
    # ---- MCU 电源/晶振/复位 ----
    P += [C('C1','100nF','+3V3','GND'), C('C2','100nF','+3V3','GND'),
          C('C3','100nF','+3V3','GND'), C('C4','4.7uF','+3V3','GND','Capacitor_SMD:C_0805_2012Metric'),
          C('C5','100nF','+3V3','GND'),                       # VBAT
          C('C6','1uF','VDDA','GND'), C('C7','100nF','VDDA','GND'),
          C('C14','2.2uF','VCAP1','GND','Capacitor_SMD:C_0805_2012Metric'),
          C('C15','2.2uF','VCAP2','GND','Capacitor_SMD:C_0805_2012Metric'),
          C('C16','18pF','XTAL1','GND'), C('C17','18pF','XTAL2','GND'),
          C('C18','100nF','NRST','GND'),
          R('R3','10k','BOOT0','GND'),                        # BOOT0下拉
          R('R5','10k','FL_CS','+3V3'),                       # flash CS 上拉
          dict(ref='FB1', value='600R@100MHz', fp='Inductor_SMD:L_0805_2012Metric',
               pads={'1':'+3V3','2':'VDDA'}),
          dict(ref='Y1', value='8MHz_CL12', fp='Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm',
               pads={'1':'XTAL1','3':'XTAL2','2':'GND','4':'GND'}),
          dict(ref='SW1', value='RESET', fp='Button_Switch_SMD:SW_SPST_SKQG_WithStem',
               pads={'1':'NRST','2':'GND'}),
          dict(ref='SW2', value='BOOT', fp='Button_Switch_SMD:SW_SPST_SKQG_WithStem',
               pads={'1':'BOOT0','2':'+3V3'}),
    ]
    P += [dict(ref='R1', value='82k', fp='Resistor_SMD:R_0603_1608Metric',
               pads={'1':'+VBAT_RAW','2':'VBAT_SENSE'}),
          C('C8','100nF','VBAT_SENSE','GND'),
          dict(ref='R4', value='1k', fp='Resistor_SMD:R_0603_1608Metric',
               pads={'1':'CUR_SENSE','2':'CUR_IN'}),
          C('C9','100nF','CUR_SENSE','GND'),
          # ---- ICM/BMP/flash 去耦 ----
          C('C21','100nF','+3V3','GND'), C('C22','1uF','+3V3','GND','Capacitor_SMD:C_0805_2012Metric'),
          C('C23','100nF','+3V3','GND'), C('C24','100nF','+3V3','GND'),
          # ---- LDO 旁路 ----
          C('C31','10uF','+5V','GND','Capacitor_SMD:C_0805_2012Metric'),
          C('C32','10uF','+3V3','GND','Capacitor_SMD:C_0805_2012Metric'),
          C('C33','100nF','+3V3','GND'),
          # ---- USB ----
          R('R7','22R','USB_DM','USB_DM_M'), R('R8','22R','USB_DP','USB_DP_M'),
          # ---- WS2812 + 蜂鸣器 + 电源LED ----
          R('R9','330R','LED_DO','WS_DIN'),
          dict(ref='D1', value='WS2812B', fp='LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm',
               pads={'1':'+5V','2':'','3':'GND','4':'WS_DIN'}),  # 官方符号:1VDD 2DOUT(NC) 3VSS 4DIN
          dict(ref='Q1', value='2N3904', fp='Package_TO_SOT_SMD:SOT-23',
               pads={'1':'BEEP_DRV','2':'GND','3':'BZ_COL'}),
          R('R6','4.7k','BEEP','BEEP_DRV'),
          R('R10','1k','+3V3','LED_G'),  # 临时占位网
          dict(ref='D2', value='PWR_LED_G', fp='LED_SMD:LED_0603_1608Metric',
               pads={'1':'LED_G','2':'GND'}),
    ]
    # ---- 蜂鸣器外接pad ----
    P.append(HDR('J11', 2, ['+5V','BZ_COL']))
    # ---- 连接器 ----
    P += [
        dict(ref='J1', value='USB_MicroB', fp='Connector_USB:USB_Micro-B_Molex-105017-0001', pads={
            '1':'+5V','2':'USB_DM_M','3':'USB_DP_M','4':'','5':'GND','6':'GND'}),
        TP('J2','+VBAT_RAW',3.0), TP('J3','GND',3.0),           # 5V来自外部BEC的VBAT? 设计: FC由BEC 5V供电
        TP('J4','CUR_IN',2.0),
        HDR('J5', 4, ['+5V','UART1_TX','UART1_RX','GND']),
        HDR('J6', 4, ['+5V','UART2_TX','UART2_RX','GND']),
        HDR('J7', 4, ['+5V','UART3_TX','UART3_RX','GND']),
        HDR('J8', 4, ['M1','M2','M3','M4']),
        HDR('J9', 3, ['GND','GND','GND']),
        HDR('J10',4, ['+3V3','SWDIO','SWCLK','GND']),
    ]
    # ---- 5V输入pad ----
    P += [TP('J12','+5V',3.0)]
    # ---- 安装孔 ----
    for i,(x,y) in enumerate([(-15.25,-15.25),(15.25,-15.25),(-15.25,15.25),(15.25,15.25)],1):
        P.append(dict(ref=f'H{i}', value='M3', fp='MountingHole:MountingHole_3.2mm_M3',
                      pads={}, meta={'pos':(x,y)}))
    return P

# ============ 门1: 网表健全性 ============
def check_nets(parts):
    nets = {}
    for p in parts:
        for pin, net in p['pads'].items():
            if net == '': continue
            nets.setdefault(net, []).append((p['ref'], pin))
    errs, warns = [], []
    for net, conns in sorted(nets.items()):
        if len(conns) < 2:
            errs.append(f'门1 FAIL: 网络 {net} 只有1端: {conns}')
    # 单端网络白名单: 无
    nc = [(p['ref'], pin) for p in parts for pin, net in p['pads'].items() if net == '']
    return nets, errs, warns, nc

# ============ 门2: pinmap 双源 diff ============
def check_pinmap():
    with open(os.path.join(HERE,'f405_kicad_pins.json')) as f:
        official = {int(n): name for n, name in json.load(f)}
    diffs = [(no, official[no], F405_LQFP64[no]) for no in F405_LQFP64
             if official[no] != F405_LQFP64[no]]
    # Betaflight 锚点断言
    anchors = {'PA5':21,'PA6':22,'PA7':23,'PA4':20,'PC3':11,'PB6':58,'PB7':59,
               'PB12':33,'PB13':34,'PB14':35,'PB15':36,'PA9':42,'PA10':43,
               'PA2':16,'PA3':17,'PC10':51,'PC11':52,'PA11':44,'PA12':45,
               'PC6':37,'PC7':38,'PC8':39,'PC9':40,'PA15':50,'PC13':2,'PC5':25,'PC4':24}
    bad = [(n, P(n), exp) for n, exp in anchors.items() if P(n) != exp]
    return official, diffs, bad

def P(name):
    ns = [k for k, v in F405_LQFP64.items() if v == name]
    assert len(ns) == 1, f'{name}: 歧义 {ns}'
    return ns[0]

# ============ 门3: 供电规则 ============
def check_supply(parts, nets):
    errs = []
    def has_net(net): return net in nets and len(nets[net]) >= 2
    if not (has_net('VCAP1') and has_net('VCAP2')): errs.append('门3: VCAP 电容缺失')
    vcaps = [p for p in parts if p['ref'] in ('C14','C15')]
    if [p['value'] for p in vcaps] != ['2.2uF','2.2uF']: errs.append('门3: VCAP 电容值不是2×2.2uF')
    mcu = [p for p in parts if p.get('mcu')][0]['pads']
    if any(mcu[str(no)] != 'VCAP1' for no in [31]) : errs.append('门3: pin31 未接VCAP1')
    if any(mcu[str(no)] != 'VCAP2' for no in [47]) : errs.append('门3: pin47 未接VCAP2')
    if 'NRST' in nets and ('C18','1') not in [tuple(c) for c in nets['NRST']]:
        errs.append('门3: NRST 无100nF')
    if ('R3','1') not in [tuple(c) for c in nets['BOOT0']]: errs.append('门3: BOOT0 无10k下拉')
    # 每个 3V3 IC 至少一顆 100n (ICM/BMP/flash/MCU 分组已有)
    for net in ['+3V3','GND','+5V','VDDA']:
        if not has_net(net): errs.append(f'门3: 网络 {net} 不健全')
    if 'GND' not in nets or len(nets['GND']) < 40: errs.append('门3: GND 连接数异常少')
    return errs

# ============ 门5: 功耗预算 ============
def check_power():
    rows = [('F405 @168MHz', 90), ('ICM-42688-P', 5), ('BMP390', 1), ('W25Q128 写入峰值', 25),
            ('WS2812 单颗白光', 60), ('蜂鸣器(经NPN)', 30), ('其他余量', 100)]
    total = sum(v for _, v in rows) / 1000.0
    print(f'门5 功耗预算: 合计 {total*1000:.0f} mA @3.3V | AMS1117-3.3 额定 1A(热受限~0.8A) '
          f'| 压差5→3.3 裕量 {"OK" if total < 0.5 else "偏紧"} ({total/0.8*100:.0f}%负载)')
    for n, v in rows: print(f'   {n:22s} {v:>4d} mA')
    return total

# ============ 网表输出 (KiCad格式, 供阶段四对照DRC) ============
def gen_netlist(parts, path):
    nets, errs, warns, nc = check_nets(parts)
    assert not errs, errs
    lines = ['(export (version "E")', '(design (source "fc.py") (date "2026") (tool "fc-gen"))',
             '(components']
    for p in parts:
        lines.append(f'  (comp (ref "{p["ref"]}") (value "{p["value"]}") (footprint "{p["fp"]}"))')
    lines.append(')')
    lines.append('(nets')
    for i, (net, conns) in enumerate(sorted(nets.items()), 1):
        lines.append(f'  (net (code {i}) (name "{net}")')
        for ref, pin in conns:
            lines.append(f'    (node (ref "{ref}") (pin "{pin}"))')
        lines.append('  )')
    lines.append('))')
    open(path, 'w').write('\n'.join(lines))
    return len(nets), nc

def main():
    parts = build_parts()
    if 'gen' in sys.argv or 'check' in sys.argv:
        official, diffs, bad = check_pinmap()
        print(f'门2 pinmap: 64脚官方符号diff={len(diffs)}处 锚点断言={len(bad)}错')
        for d in diffs: print('  DIFF', d)
        for b in bad: print('  BAD ', b)
        nets, errs, warns, nc = check_nets(parts)
        print(f'门1 网表: {len(parts)}元件 {len(nets)}网络 单端网={len(errs)} NC={len(nc)}')
        for e in errs: print(' ', e)
        s_errs = check_supply(parts, nets)
        print(f'门3 供电: {"PASS" if not s_errs else s_errs}')
        for e in s_errs: print(' ', e)
        check_power()
        if not (errs or s_errs or diffs or bad):
            n, nc = gen_netlist(parts, os.path.join(HERE, 'fc.net'))
            print(f'✅ 5门(除门4)全绿 → fc.net 写入: {n}网络, NC脚 {len(nc)}')
        else:
            print('❌ 有门未过, 不落盘'); sys.exit(1)

if __name__ == '__main__':
    main()
