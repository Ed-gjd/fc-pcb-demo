# fc-pcb-demo · STM32F405 四层最小飞控

一块 40×40 mm 四层飞控板的设计与打样资料：STM32F405 主控 + ICM-42688-P IMU + BMP390 气压计，含 KiCad 工程、Gerber、BOM 与 3D 预览。

## 目录

- `pcb/` — KiCad 9 工程（原理图、PCB、库、自动布线/产出脚本）
- `gerber/` — 打样 Gerber、钻孔文件、坐标文件
- `reports/` — BOM（32 项，含立创编号）、引脚映射审计、3D 预览、构建台账
- `datasheets/` — 关键器件原厂数据手册（版权归原厂）

## 使用

1. KiCad 9 打开 `pcb/fc.kicad_pcb` 查看/修改设计
2. 打样：把 `gerber/` 内文件打包上传板厂
3. 采购：BOM 见 `reports/BOM.md`

## 说明

- 定位：最小系统验证板，用于学习四层板设计与打样流程，不是量产型号。
- 第三方资料：数据手册版权归 ST / Bosch / TDK InvenSense；Betaflight target 参考头文件等第三方代码不随仓库分发，见其上游项目。
- 许可证：暂未声明（默认保留所有权利）；如需引用或复用，请先联系作者。
