#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段三: Gerber/钻孔/CPL/BOM/target.h 产出
用AppImage python跑(pcbnew只读), 或venv跑纯BOM部分: 子命令 gerber|bom|target
"""
import os, sys, csv, subprocess, json
from fc import build_parts

HERE = os.path.dirname(os.path.abspath(__file__))
KC   = os.path.expanduser('~/fc-pcb-demo/tools/squashfs-root')
KCLI = f'{KC}/usr/bin/kicad-cli'
BOARD = os.path.join(HERE, 'fc.kicad_pcb')
OUT  = os.path.abspath(os.path.join(HERE, '..', 'gerber'))
REP  = os.path.abspath(os.path.join(HERE, '..', 'reports'))

# 立创编号: 只填高置信度经典料, 其余"待查"
LCSC = {
 'AMS1117-3.3':'C6186', '100nF':'C14663', '4.7uF':'C16780(0805待核)', '2.2uF':'C43643(0805待核)',
 '10k':'C25804', '4.7k':'C25999', '1k':'C21190', '330R':'C23138(待核)', '22R':'C23345(待核)',
 '82k':'C25836(待核)', '18pF':'C1648(待核)', '10uF':'C15850(0805待核)',
 'W25Q128JVSIQ':'C97521(待核)', 'USBLC6-2SC6':'C7519(待核)', '2N3904':'C20526(待核)',
 'STM32F405RGT6':'C40676(待核)', 'ICM-42688-P':'待查', 'BMP390':'C725325(待核)',
 'WS2812B':'C114586(待核)', '8MHz_CL12':'待查', '600R@100MHz':'C1017(待核)',
}
def bom():
    parts = build_parts()
    agg = {}
    for p in parts:
        if p['ref'].startswith('H'): continue
        key = (p['value'], p['fp'])
        agg.setdefault(key, []).append(p['ref'])
    rows = sorted([(v, f, len(rs), ' '.join(rs)) for (v, f), rs in agg.items()])
    path = os.path.join(REP, 'BOM.csv')
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['值', '封装', '数量', '参考位', '立创编号'])
        for v, f, n, rs in rows:
            w.writerow([v, f, n, rs, LCSC.get(v, '待查')])
    md = ['# BOM — F405 最小飞控 (%d 项, 装孔除外)\n' % len(rows),
          '| 值 | 封装 | 数量 | 参考位 | 立创编号 |', '|---|---|---|---|---|']
    for v, f, n, rs in rows:
        md.append(f"| {v} | {f} | {n} | {rs} | {LCSC.get(v,'待查')} |")
    open(os.path.join(REP, 'BOM.md'), 'w').write('\n'.join(md))
    print(f'✅ BOM → {path} ({len(rows)}行)')

def target():
    t = '''/*
 * target.h 草稿 — fc-pcb-demo 最小飞控 (生成于阶段三, 未编译验证)
 * MCU: STM32F405RGT6, 参考锚点: betaflight 4.3.2 MATEKF405/OMNIBUSF4/SPRACINGF4EVO
 * 编译验证不在本demo范围; 仅供板子点亮后的固件接入起点
 */
#define TARGET_BOARD_NAME "FCPCBDEMO405"

#define USE_TARGET_CONFIG

// ---- 时钟/系统 ----
#define I2C1_SCL_PIN PB6
#define I2C1_SDA_PIN PB7

// ---- UART ----
#define USE_UART1
#define UART1_TX_PIN PA9   // RC/ELRS
#define UART1_RX_PIN PA10
#define USE_UART2
#define UART2_TX_PIN PA2
#define UART2_RX_PIN PA3
#define USE_UART3
#define UART3_TX_PIN PC10
#define UART3_RX_PIN PC11

// ---- SPI1: ICM-42688-P ----
#define USE_SPI
#define USE_SPI1
#define SPI1_SCK_PIN PA5
#define SPI1_MISO_PIN PA6
#define SPI1_MOSI_PIN PA7
#define USE_GYRO_SPI_ICM42688P
#define GYRO_1_CS_PIN PA4
#define GYRO_1_EXTI_PIN PC3
#define GYRO_1_ALIGN CW180_DEG

// ---- I2C1: BMP390 (地址0x77, CSB->VDDIO) ----
#define USE_I2C
#define USE_I2C_DEVICE_1
#define USE_BARO_BMP390  // 4.3: USE_BARO_BMP388 覆盖390, 以实际分支为准

// ---- SPI2: W25Q128 黑匣子 ----
#define USE_SPI2
#define SPI2_SCK_PIN PB13
#define SPI2_MISO_PIN PB14
#define SPI2_MOSI_PIN PB15
#define USE_FLASH_W25Q128
#define FLASH_CS_PIN PB12

// ---- 电机 TIM8 CH1-4 DShot600 ----
#define USE_DSHOT
#define MOTOR1_PIN PC6
#define MOTOR2_PIN PC7
#define MOTOR3_PIN PC8
#define MOTOR4_PIN PC9

// ---- ADC ----
#define USE_ADC
#define VBAT_ADC_PIN PC5        // 82k/10k, scaledefault = 1100 * 92 / 10 / 100 ≈ 待标定
#define VBAT_SCALE_DEFAULT 1100 // 上电后用BF命令校准
#define CURRENT_METER_ADC_PIN PC4
#define CURRENT_METER_SCALE_DEFAULT 400 // 待按ESC标定

// ---- LED / 蜂鸣器 / 按键 ----
#define USE_LED_STRIP
#define LED_STRIP_PIN PA15      // TIM2_CH1
#define USE_BEEPER
#define BEEPER_PIN PC13         // NPN驱动, 低电平导通
#define BEEPER_INVERTED

// ---- USB ----
#define USE_VCP
#define USB_DETECT_THRESHOLD 2.6 // 无VBUS检测脚, 由VCP自动
'''
    path = os.path.join(REP, 'target.h.draft')
    open(path, 'w').write(t)
    print('✅ target.h草稿 →', path)

def gerber():
    os.makedirs(OUT, exist_ok=True)
    r = subprocess.run(['env','-u','LD_LIBRARY_PATH', KCLI, 'pcb','export','gerbers',
        '--layers','F.Cu,F.Mask,F.SilkS,B.Cu,B.Mask,B.SilkS,In1.Cu,In2.Cu,Edge.Cuts',
        '-o', OUT + '/fc-', BOARD], capture_output=True, text=True)
    print(r.stdout[-300:], r.stderr[-300:])
    r2 = subprocess.run(['env','-u','LD_LIBRARY_PATH', KCLI, 'pcb','export','drill',
        '--format','excellon','--drill-for-plated-slots','--excellon-units','mm',
        '-o', OUT + '/', BOARD], capture_output=True, text=True)
    print(r2.stdout[-200:], r2.stderr[-200:])
    r3 = subprocess.run(['env','-u','LD_LIBRARY_PATH', KCLI, 'pcb','export','pos',
        '--format','csv','--units','mm','--side','front','-o', OUT + '/fc-pos.csv', BOARD],
        capture_output=True, text=True)
    print(r3.stdout[-200:], r3.stderr[-200:])
    print('✅ Gerber/钻孔/CPL →', OUT)

if __name__ == '__main__':
    cmd = sys.argv[1]
    dict(bom=bom, target=target, gerber=gerber)[cmd]()
