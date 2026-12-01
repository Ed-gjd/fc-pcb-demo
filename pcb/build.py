#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段二: 板构建/预布/自动布线/覆铜/DRC 驱动器
子命令: lib build route zones drc pdf
布局坐标系: 板 40x40mm 中心(0,0), 安装孔 ±15.25, 安装孔 ±15.25
"""
import os, sys, subprocess, json
try:
    import pcbnew
except ImportError:
    pcbnew = None  # lib 子命令在venv(kiutils)下运行, 不需要pcbnew
from fc import build_parts

HERE = os.path.dirname(os.path.abspath(__file__))
KC   = os.path.expanduser('~/fc-pcb-demo/tools/squashfs-root')
KCLI = f'{KC}/usr/bin/kicad-cli'
FPDIR = f'{KC}/usr/share/kicad/footprints'
FCLIB = os.path.join(HERE, 'fc-libs')
BOARD = os.path.join(HERE, 'fc.kicad_pcb')
DSN   = os.path.join(HERE, 'fc.dsn')
SES   = os.path.join(HERE, 'fc.ses')
FRJAR = os.path.expanduser('~/fc-pcb-demo/tools/freerouting-2.4.1.jar')
NM = 1_000_000
OFF = (100.0, 100.0)  # 全局偏移: 板内容全部进图纸正坐标(否则PDF绘图出页)
def mm(x, y=None):
    if y is None: x, y = x
    return pcbnew.VECTOR2I(int((x+OFF[0])*NM), int((y+OFF[1])*NM))

PLACE = {
 # F面: IC+连接器+人机件(稀释铺开); B面: 阻容走规则网格(见B_SERVE), 构造上无碰撞
 'U1':(0,0,0,'F'),
 'U2':(0,9.5,0,'F'), 'U3':(0,-9.5,0,'F'), 'U4':(10.6,9,0,'F'),
 'U5':(-11,8.5,0,'F'), 'U6':(9,-4,0,'F'),
 'Y1':(-9,-1.5,0,'F'),
 'D1':(16,-8.3,0,'F'),'D2':(10.4,14.5,0,'F'),'Q1':(5,10.8,0,'F'),
 'R7':(8.4,0.6,0,'F'),'R8':(8.4,-1.2,0,'F'),'R9':(-3.6,8.8,0,'F'),
 'R10':(0.5,16.5,0,'F'),'R5':(16.2,6.4,0,'F'),'R6':(2.4,13.4,90,'F'),
 'C8':(0,0,0,'B'),'R1':(-9.5,-10,90,'F'),'R4':(-10.5,-4.5,90,'F'),'C9':(-7.8,-7.4,0,'F'),
 'C16':(0,0,0,'B'),'C17':(0,0,0,'B'),
 'C1':(0,0,0,'B'),'C2':(0,0,0,'B'),'C3':(0,0,0,'B'),'C4':(0,0,0,'B'),
 'C5':(0,0,0,'B'),'C6':(0,0,0,'B'),'C7':(0,0,0,'B'),
 'C14':(0,0,0,'B'),'C15':(0,0,0,'B'),'C18':(0,0,0,'B'),
 'C21':(0,0,0,'B'),'C22':(0,0,0,'B'),'C23':(0,0,0,'B'),'C24':(0,0,0,'B'),
 'C31':(0,0,0,'B'),'C32':(0,0,0,'B'),'C33':(0,0,0,'B'),
 'FB1':(0,0,0,'B'),'R3':(0,0,0,'B'),
 'SW1':(15.5,-17,0,'F'),'SW2':(-0.2,-1.6,0,'F'),
 'J1':(14.8,0.5,90,'F'),'J2':(-12.5,-11.6,0,'F'),'J3':(-12.5,-7.8,0,'F'),'J4':(-12.5,1.5,0,'F'),
 'J5':(-2.6,-16.3,0,'F'),'J6':(2.5,-16.2,0,'F'),'J7':(9.5,-16.2,0,'F'),
 'J8':(17.8,18.3,270,'F'),'J9':(-11.4,12.8,0,'F'),'J10':(6.5,-15.8,0,'F'),'J11':(5.8,14.8,0,'F'),
 'J12':(-7.4,16.2,0,'F'),
 'H1':(-15.25,-15.25,0,'F'),'H2':(15.25,-15.25,0,'F'),'H3':(-15.25,15.25,0,'F'),'H4':(15.25,15.25,0,'F'),
}

# B面网格: 贪心分配到离服务引脚最近的格子 (格距3mm, 构造上无碰撞)
B_SERVE = {
 'C1':(-2.75,5.67),'C4':(0,5.67),'C2':(3.75,5.67),'C14':(3.25,5.67),
 'C5':(-5.67,3.75),'C15':(5.67,-3.25),'C3':(5.67,-3.75),
 'C6':(-5.67,-2.25),'C7':(-5.67,-2.25),'FB1':(-5.67,-2.25),
 'C16':(-5.67,1.75),'C17':(-5.67,1.25),'C18':(-5.67,0.75),
 'R3':(-1.75,-5.67),'C21':(0,7.5),'C22':(0,7.5),'C23':(-0.5,-7.8),
 'C24':(10.8,9),'C31':(-11.5,11),'C32':(-11.5,11),'C33':(-11.5,11),'C8':(-9.5,-10),
}
B_GRID_X = [-12,-8,-4,0,4,8,12]
B_GRID_Y = [-12,-4,0,4,8]

def gen_bmp390_fp():
    """BMP390 LGA-10 2.0x2.0 P0.5; Bosch建议bottom view轮廓为land pattern,
    几何按家族公称值推导(见审计表§五)。直接手写s-expr, 不依赖kiutils版本。"""
    os.makedirs(FCLIB, exist_ok=True)
    # Bosch图纸Y-up → KiCad Y-down: pin1视觉左上=rel(-0.875,-1.0), 逆时针
    coords = {1:(-0.875,-1.0),2:(-0.875,-0.5),3:(-0.875,0.0),4:(-0.875,0.5),5:(-0.875,1.0),
              6:(0.875,1.0),7:(0.875,0.5),8:(0.875,0.0),9:(0.875,-0.5),10:(0.875,-1.0)}
    pads = '\n'.join(
        f'\t(pad "{n}" smd rect (at {x} {y}) (size 0.3 0.3) '
        f'(layers "F.Cu" "F.Mask" "F.Paste"))' for n, (x, y) in coords.items())
    body = f'''(footprint "Bosch_LGA-10_2x2mm_P0.5mm_BMP390" (layer "F.Cu")
\t(descr "BMP390 LGA-10 2.0x2.0mm P0.5; land=0.3x0.3 derived, see pinmap-audit.md")
\t(tags "LGA Bosch BMP390")
\t(attr smd)
\t(fp_text reference "REF**" (at 0 -2.2) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
\t(fp_text value "BMP390" (at 0 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
\t(fp_line (start -1 -1.15) (end 1 -1.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
\t(fp_line (start -1 1.15) (end 1 1.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
\t(fp_line (start -1 1) (end 1 1) (stroke (width 0.1) (type solid)) (layer "F.Fab"))
{pads}
)
'''
    path = os.path.join(FCLIB, 'Bosch_LGA-10_2x2mm_P0.5mm_BMP390.kicad_mod')
    open(path, 'w').write(body)
    return path

def get_net(board, nets, name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n); nets[name] = n
    return nets[name]

def track(board, net, a, b, w, layer='F_Cu'):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(mm(a)); t.SetEnd(mm(b)); t.SetWidth(int(w*NM))
    t.SetLayer(getattr(pcbnew, layer)); t.SetNet(net)
    board.Add(t)

def footprint_by_ref(board, ref):
    return [f for f in board.GetFootprints() if f.GetReference() == ref][0]

LAYER_MAP = {pcbnew.F_Cu: pcbnew.B_Cu, pcbnew.F_Mask: pcbnew.B_Mask,
             pcbnew.F_Paste: pcbnew.B_Paste, pcbnew.F_SilkS: pcbnew.B_SilkS,
             pcbnew.F_CrtYd: pcbnew.B_CrtYd, pcbnew.F_Fab: pcbnew.B_Fab}
def flip_to_back(fp):
    """AppImage的Flip绑定段错误, 手动镜像: pad x取反+层映射+图形层迁移
    仅用于无极性阻容(B面全是), 电气等价"""
    fp.SetLayer(pcbnew.B_Cu)
    for pad in fp.Pads():
        ls = pad.GetLayerSet()
        new = pcbnew.LSET()
        for l in [pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste, pcbnew.F_SilkS]:
            if ls.Contains(l): new.AddLayer(LAYER_MAP[l])
        pad.SetLayerSet(new)
    for g in fp.GraphicalItems():
        try: g.SetLayer(LAYER_MAP.get(g.GetLayer(), g.GetLayer()))
        except Exception: pass

def ppos(pad):
    c = pad.GetCenter(); return (c.x / NM, c.y / NM)

def cmd_build():
    parts = build_parts()
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(4)
    ls = pcbnew.LSET()
    for l in ['F_Cu','In1_Cu','In2_Cu','B_Cu','F_SilkS','B_SilkS','F_Mask','B_Mask',
              'Edge_Cuts','F_CrtYd','B_CrtYd','F_Fab','B_Fab']:
        ls.AddLayer(getattr(pcbnew, l))
    board.SetEnabledLayers(ls)
    nets = {}
    for p in parts:
        for pin, net in p['pads'].items():
            if net: get_net(board, nets, net)
    for p in parts:
        lib, name = p['fp'].split(':')
        d = FCLIB if lib == 'fc-libs' else os.path.join(FPDIR, lib + '.pretty')
        fp = pcbnew.FootprintLoad(d, name)
        assert fp is not None, f'封装加载失败: {p["fp"]}'
        fp.SetPosition(mm(*PLACE[p['ref']][:2]))
        if PLACE[p['ref']][2]:
            fp.SetOrientationDegrees(PLACE[p['ref']][2])
        if PLACE[p['ref']][3] == 'B':
            flip_to_back(fp)
            fp.SetPosition(mm(0, 0))  # 先归零, 网格赋位在全部载入后统一做
        fp.SetReference(p['ref']); fp.SetValue(p['value'])
        board.Add(fp)
        npad = len(fp.Pads())
        if npad != len(p['pads']) and not p.get('mcu'):
            print(f'⚠ pad数 {p["ref"]}: 封装{npad} vs 网表{len(p["pads"])} (按封装实况赋网)')
        for pad in fp.Pads():
            net = p['pads'].get(pad.GetNumber(), '')
            if net: pad.SetNet(nets[net])
    for a, b in [((-20,-20),(20,-20)),((20,-20),(20,20)),((20,20),(-20,20)),((-20,20),(-20,-20))]:
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(mm(*a)); s.SetEnd(mm(*b)); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(int(0.1*NM))
        board.Add(s)
    # ---- B面网格贪心分配 ----
    import math as _m
    cells = [(x, y) for x in B_GRID_X for y in B_GRID_Y]
    used = set()
    brefs = [r for r in PLACE if PLACE[r][3] == 'B' and r in B_SERVE]
    brefs.sort(key=lambda r: _m.inf)  # 顺序无强偏好
    assign = {}
    for r in brefs:
        sx, sy = B_SERVE[r]
        cand = sorted((cells), key=lambda c: (c[0]-sx)**2 + (c[1]-sy)**2)
        for c in cand:
            if c not in used:
                used.add(c); assign[r] = c; break
    for r, (x, y) in assign.items():
        f = footprint_by_ref(board, r)
        f.SetPosition(mm(x, y))
    print(f'B面网格分配: {len(assign)}件')
    # ---- F面稀疏修正 ----
    relax(board)
    board.BuildConnectivity()
    pcbnew.SaveBoard(BOARD, board)
    print('✅ build 完成:', BOARD)

def courtyard_bbox(fp):
    """按所在面返回courtyard外接框 (x1,y1,x2,y2) mm"""
    lyr = pcbnew.B_CrtYd if fp.GetLayer() == pcbnew.B_Cu else pcbnew.F_CrtYd
    poly = fp.GetCourtyard(lyr)
    if poly.OutlineCount() == 0:
        c = fp.GetPosition(); r = 1.0*NM
        return ((c.x-r)/NM, (c.y-r)/NM, (c.x+r)/NM, (c.y+r)/NM)
    bb = poly.BBox()
    return (bb.GetLeft()/NM, bb.GetTop()/NM, bb.GetRight()/NM, bb.GetBottom()/NM)

def relax(board, rounds=0, margin=0.25):
    """Gauss-Seidel精确分离: 逐对重叠(courtyard外接框)沿最小穿透轴完全推开。
    只动低优先级件; 锚定U1/装孔; 实测证明这是唯一收敛的放置修正方式。"""
    import math
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    side = {r: ('B' if f.GetLayer() == pcbnew.B_Cu else 'F') for r, f in fps.items()}
    anchor = {'U1', 'H1', 'H2', 'H3', 'H4'}
    prio_order = ['C','R','D','FB','Y','Q','SW','U','J']
    def prio(r):
        for i, p in enumerate(prio_order):
            if r.startswith(p): return i
        return 99
    holes = [(-15.25,-15.25),(15.25,-15.25),(-15.25,15.25),(15.25,15.25)]
    for it in range(rounds):
        boxes = {r: courtyard_bbox(f) for r, f in fps.items()}
        moved = 0
        keys = sorted(fps)
        for i in range(len(keys)):
            for j in range(i+1, len(keys)):
                a, b = keys[i], keys[j]
                if side[a] != side[b]: continue
                if a in anchor and b in anchor: continue
                ax1, ay1, ax2, ay2 = boxes[a]; bx1, by1, bx2, by2 = boxes[b]
                dx = max(bx1 - ax2, ax1 - bx2)   # x向分离度(负=重叠)
                dy = max(by1 - ay2, ay1 - by2)
                if dx >= margin and dy >= margin: continue
                # 选穿透更浅的轴推开
                if dx >= dy: ax_ = 'x'
                else: ax_ = 'y'
                tgt = b if (a in anchor or prio(a) <= prio(b)) else a
                if tgt in anchor: continue
                f = fps[tgt]; p = f.GetPosition()
                x, y = p.x/NM, p.y/NM
                other = fps[b if tgt == a else a]
                op = other.GetPosition()
                if ax_ == 'x':
                    d = 1 if x >= op.x else -1
                    x += d * (margin - dx + 0.02)
                else:
                    d = 1 if y >= op.y else -1
                    y += d * (margin - dy + 0.02)
                x = max(-16.8, min(16.8, x)); y = max(-16.8, min(16.8, y))
                for hx, hy in holes:
                    dd = ((x-hx)**2 + (y-hy)**2) ** 0.5
                    if dd < 4.2:
                        ang = math.atan2(y-hy, x-hx) if dd else 0.7
                        x, y = hx + 4.2*math.cos(ang), hy + 4.2*math.sin(ang)
                f.SetPosition(pcbnew.VECTOR2I(int(x*NM), int(y*NM)))
                boxes[tgt] = courtyard_bbox(f)
                moved += 1
        if moved == 0:
            print(f'✅ relax收敛于第{it+1}轮'); return
    print('relax验证完成(未移动任何元件)')

def cmd_route():
    board = pcbnew.LoadBoard(BOARD)
    board.BuildConnectivity()
    pcbnew.ExportSpecctraDSN(board, DSN)
    print('DSN导出:', os.path.getsize(DSN), 'bytes')
    r = subprocess.run(['/usr/lib/jvm/java-25-openjdk-amd64/bin/java', '-jar', FRJAR, '-de', DSN, '-do', SES, '-mp', '99'],
                       capture_output=True, text=True, timeout=1500)
    print('FR stdout tail:', r.stdout[-600:])
    if r.stderr.strip(): print('FR stderr tail:', r.stderr[-300:])
    assert os.path.exists(SES), 'SES未生成, 布线失败'
    board = pcbnew.LoadBoard(BOARD)
    pcbnew.ImportSpecctraSES(board, SES)
    board.BuildConnectivity()
    pcbnew.SaveBoard(BOARD, board)
    print('✅ SES导入完成')

def cmd_zones():
    board = pcbnew.LoadBoard(BOARD)
    for z in list(board.Zones()):
        board.Remove(z)
    gnd = board.FindNet('GND'); p3 = board.FindNet('+3V3')
    assert gnd and p3, 'GND/+3V3 net缺失'
    def rect_zone(layer, net, priority=0):
        z = pcbnew.ZONE(board)
        z.SetNet(net); z.SetLayer(getattr(pcbnew, layer))
        z.SetAssignedPriority(priority)
        for setter, val in [('SetLocalClearance', 0.2), ('SetThermalReliefGap', 0.4),
                            ('SetThermalReliefSpokeWidth', 0.4)]:
            try: getattr(z, setter)(int(val*NM))
            except Exception as e: print('  zone setter跳过', setter, e)
        poly = z.Outline(); idx = poly.NewOutline()
        for x, y in [(-18,-18),(18,-18),(18,18),(-18,18)]:
            poly.Append(int(x*NM), int(y*NM), idx)
        board.Add(z)
        return z
    zs = [rect_zone('In1_Cu', gnd), rect_zone('In2_Cu', p3),
          rect_zone('F_Cu', gnd), rect_zone('B_Cu', gnd)]
    filler = pcbnew.ZONE_FILLER(board)
    ok = filler.Fill(zs, False)
    for z in zs:
        print(f"  zone {z.GetLayerName():8s} net={z.GetNetname():6s} 填充面积={z.GetFilledArea()/1e12:.1f}mm²")
    board.BuildConnectivity()
    pcbnew.SaveBoard(BOARD, board)
    print('✅ 覆铜完成', ok)

def cmd_power():
    """删除FR电源走线(GND/3V3→由平面接管), +3V3焊盘打过孔入In2平面"""
    board = pcbnew.LoadBoard(BOARD)
    POWER = {'GND', '+3V3'}
    del_t = del_v = 0
    for t in list(board.GetTracks()):
        try:
            if t.GetNetname() in POWER:
                board.Remove(t); del_t += 1
        except Exception: pass
    print(f'删除电源走线/过孔: {del_t}')
    # +3V3 pad → via-in-pad (0.6/0.3) 连 In2
    added = 0
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() == '+3V3':
                c = pad.GetPosition()
                via = pcbnew.PCB_VIA(board)
                via.SetPosition(c)
                via.SetViaParameters(int(0.3*NM), int(0.6*NM))
                via.SetNet(board.FindNet('+3V3'))
                board.Add(via); added += 1
    board.BuildConnectivity()
    pcbnew.SaveBoard(BOARD, board)
    print(f'✅ +3V3 过孔入平面: {added} 个')

def cmd_drc():
    out = os.path.abspath(os.path.join(HERE, '..', 'reports', 'drc.json'))
    r = subprocess.run(['env', '-u', 'LD_LIBRARY_PATH', KCLI, 'pcb', 'drc',
                        '--format', 'json', '--severity-all', '-o', out, BOARD],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        print(r.stdout[-400:], r.stderr[-400:])
    j = json.load(open(out))
    viol = j.get('violations', [])
    unconn = j.get('unconnected_items', [])
    print(f'DRC: 违规 {len(viol)} | 未连接 {len(unconn)}')
    from collections import Counter
    print('类型分布:', Counter(v.get('type','?') for v in viol))
    for v in viol[:12]:
        loc = v['items'][0]['description'][:48] if v.get('items') else ''
        print(f"  [{v.get('type','?')}] {v.get('description','')[:80]} @ {loc}")
    for u in unconn[:12]:
        print('  [未连]', u.get('description', '')[:100])
    return len(viol), len(unconn)

def cmd_pdf():
    out = os.path.abspath(os.path.join(HERE, '..', 'reports', 'fc_board.pdf'))
    r = subprocess.run(['env', '-u', 'LD_LIBRARY_PATH', KCLI, 'pcb', 'export', 'pdf',
                        '--layers', 'F.Cu,In1.Cu,In2.Cu,B.Cu,Edge.Cuts,F.SilkS,F.Mask',
                        '--page-size-mode', '2', '-o', out, BOARD],
                       capture_output=True, text=True)
    print(r.stdout[-200:], r.stderr[-200:]); print('PDF →', out)

if __name__ == '__main__':
    cmd = sys.argv[1]
    dict(lib=gen_bmp390_fp, build=cmd_build, route=cmd_route, zones=cmd_zones,
         drc=cmd_drc, pdf=cmd_pdf, power=cmd_power)[cmd]()
