# 引脚映射审计表 — F405 最小飞控 (gate 1 留痕)

生成: 阶段一步骤4 | 方式: Betaflight 4.3.2 target 锚点 + KiCad官方符号机械提取 + 数据手册功能规则
状态: 用户已批"连续执行"，本表为留痕自检，闸3(下单)仍归用户

## 一、锚点来源

| 源 | 文件 | 用途 |
|---|---|---|
| Betaflight 4.3.2 | refs/target_MATEKF405.h (178行) | SPI1 gyro / EXTI / UART / ADC 主锚 |
| Betaflight 4.3.2 | refs/target_OMNIBUSF4.h (310行) | SPI2 flash (PB12) 锚 |
| Betaflight 4.3.2 | refs/target_SPRACINGF4EVO.h (206行) | LED_STRIP PA15 锚 |
| KiCad 官方符号 | pcb/f405_kicad_pins.json (64脚) | 引脚号↔名称 源1 (机械提取) |
| DS-000347 v1.2 p19 | ICM-42688-P 14脚表 | RESV 必须GND, FSYNC不用接GND |
| BST-BMP390-DS002-07 p46 | BMP390 10脚表 | I2C strapping: CSB→VDDIO, SDO→GND |
| DM00037051 p59 | 脚注2 | PC13-15 输出≤3mA/2MHz → 蜂鸣器必须NPN |

## 二、功能引脚冻结表

| 功能 | MCU脚名 | LQFP64脚号 | 锚点依据 |
|---|---|---|---|
| HSE 8MHz | PH0/PH1 | 5/6 | F405 通用 |
| SPI1 SCK/MISO/MOSI | PA5/PA6/PA7 | 21/22/23 | MATEKF405 同名定义 |
| ICM-42688 CS | PA4 | 20 | MATEKF405 SPI1 习惯 |
| ICM-42688 INT1 | PC3 | 11 | MATEKF405 GYRO_1_EXTI=PC3 |
| I2C1 SCL/SDA (BMP390) | PB6/PB7 | 58/59 | F405 I2C1 标准AF |
| SPI2 SCK/MISO/MOSI | PB13/PB14/PB15 | 34/35/36 | OMNIBUSF4+MATEKF405 同定义 |
| Flash CS | PB12 | 33 | OMNIBUSF4 FLASH_CS=PB12 |
| UART1 TX/RX (RC) | PA9/PA10 | 42/43 | 三锚点一致 |
| UART2 TX/RX (pad) | PA2/PA3 | 16/17 | 三锚点一致 |
| UART3 TX/RX (pad) | PC10/PC11 | 51/52 | MATEKF405 |
| USB DM/DP | PA11/PA12 | 44/45 | F405 固定 |
| Motor1-4 (TIM8 CH1-4, DShot600) | PC6/PC7/PC8/PC9 | 37-40 | 锚点 USED_TIMERS 含 TIM1+TIM8; PC6-9 无冲突 |
| LED strip (TIM2_CH1) | PA15 | 50 | SPRACINGF4EVO LED_STRIP=PA15 |
| Beeper | PC13 | 2 | MATEKF405+OMNIBUSF4 = PC13 (≤3mA→NPN驱动) |
| Button | PB2 (BOOT1) | 28 | 非关键GPIO |
| SWD | PA13/PA14 | 46/49 | 固定 |
| VBAT sense (ADC) | PC5 | 25 | MATEKF405 VBAT_ADC=PC5, 分压82k/10k |
| Current sense (ADC) | PC4 | 24 | MATEKF405 CURRENT_METER=PC4 |

## 三、备用于扩展(悬空NC)

PA0/PA1/PA8/PB0/PB1/PB3/PB4/PB5/PB8/PB9/PB10/PB11/PC0/PC1/PC2/PC12/PD2/PC14/PC15
— 均不接(印刷丝印标注), 后续版本可扩 motor5-8/OSD/SD卡。

## 四、非MCU器件关键约束

1. ICM-42688-P: pin2/3/7/10/11 RESV→GND; pin9 FSYNC→GND; SPI 4-wire
2. BMP390: I2C模式 CSB(pin6)→VDDIO, SDO(pin5)→GND(地址0x77), INT(pin7)→DNC; 3个VSS全接GND
3. W25Q128: WP/HOLD→VCC, CS 加10k上拉(复位期保持deselect)
4. WS2812: VDD→5V, 数据由3.3V直推(FC惯例), 330R串阻
5. 晶振 8MHz CL=12pF → 负载电容 2×18pF (CL=C1C2/(C1+C2)+Cs, Cs≈3p)
6. F405: VCAP_1(31)/VCAP_2(47) 各2.2uF; NRST 100nF; BOOT0 10k下拉; VDDA 磁珠+1uF+100nF

## 五、与计划偏离

- OSD(AT7456E) 与 SD卡: 维持省略(最小版)
- BMP390 走 I2C1 而非 SPI2 共总线: 降低固件集成风险, 零性能损失
- UART5/6 未引出: 3路UART pad + USB 足够最小版
