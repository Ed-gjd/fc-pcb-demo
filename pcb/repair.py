#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自动纠位: DRC→碰撞对→按优先级推开→迭代。用法: python repair.py [最大轮数]"""
import os, sys, re, json, subprocess
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
KC   = os.path.expanduser('~/fc-pcb-demo/tools/squashfs-root')
KCLI = f'{KC}/usr/bin/kicad-cli'
BOARD = os.path.join(HERE, 'fc.kicad_pcb')
DRCJ  = os.path.abspath(os.path.join(HERE, '..', 'reports', 'drc.json'))
NM = 1_000_000

FIXED = {'U1'}  # 只锚MCU和装孔; 其他都可被推动
HOLES = [(-15.25,-15.25),(15.25,-15.25),(-15.25,15.25),(15.25,15.25)]
MOVE_PRIORITY = ['C','R','D','FB','Y','SW','Q','J','U']  # 越靠前越先被推
def prio(ref):
    for i, p in enumerate(MOVE_PRIORITY):
        if ref.startswith(p): return i
    return 99

def run_drc():
    subprocess.run(['env','-u','LD_LIBRARY_PATH', KCLI, 'pcb','drc','--format','json',
                    '--severity-all','-o', DRCJ, BOARD],
                   capture_output=True, text=True, timeout=600)
    return json.load(open(DRCJ))

def refs_of(v):
    rs = set()
    for it in v.get('items', []):
        d = it.get('description','')
        m = re.search(r'of ([A-Z]+\d+)[\s\[]', d)
        if m: rs.add(m.group(1))
        m = re.search(r'^Footprint ([A-Z]+\d+)', d)
        if m: rs.add(m.group(1))
    return rs

def clamp(fp):
    p = fp.GetPosition(); x, y = p.x/NM, p.y/NM
    x = max(-16.5, min(16.5, x)); y = max(-16.5, min(16.5, y))
    for hx, hy in HOLES:
        d = ((x-hx)**2 + (y-hy)**2) ** 0.5
        if d < 4.0:
            import math
            ang = math.atan2(y-hy, x-hx) or 0.7
            x, y = hx + 4.0*math.cos(ang), hy + 4.0*math.sin(ang)
    fp.SetPosition(pcbnew.VECTOR2I(int(x*NM), int(y*NM)))

def main():
    maxr = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    for rnd in range(1, maxr+1):
        board = pcbnew.LoadBoard(BOARD)
        fps = {f.GetReference(): f for f in board.GetFootprints()}
        Bside = {r for r, f in fps.items() if f.GetLayer() == pcbnew.B_Cu}
        j = run_drc()
        bad = [v for v in j['violations']
               if v['type'] in ('shorting_items','clearance','courtyards_overlap','copper_edge_clearance')]
        unconn = len(j.get('unconnected_items', []))
        print(f'轮{rnd}: 目标类违规 {len(bad)} | 未连 {unconn}')
        if not bad:
            print('✅ 纠位收敛'); return
        moved = 0
        for v in bad:
            rs = sorted(refs_of(v) - set('H1 H2 H3 H4'.split()) - Bside, key=prio)
            if len(rs) < 2: continue
            a, b = rs[0], rs[1]   # a优先级高→推a
            if a in FIXED: a, b = b, a
            if b in FIXED and a in FIXED: continue
            fa, fb = fps.get(a), fps.get(b)
            if not fa or not fb: continue
            pa, pb = fa.GetPosition(), fb.GetPosition()
            dx, dy = pa.x-pb.x, pa.y-pb.y
            L = (dx*dx + dy*dy) ** 0.5
            if L < 1:  # 重合: 随机方向抖开
                import math, random
                ang = random.random()*6.28
                dx, dy = math.cos(ang)*NM, math.sin(ang)*NM; L = NM
            step = 0.6*NM
            fa.SetPosition(pcbnew.VECTOR2I(int(pa.x + dx/L*step), int(pa.y + dy/L*step)))
            clamp(fa); moved += 1
        pcbnew.SaveBoard(BOARD, board)
        print(f'  推开 {moved} 个元件')
        if moved == 0:
            print('⚠ 无可推对象, 提前停'); return
    j = run_drc()
    bad = [v for v in j['violations'] if v['type'] in ('shorting_items','clearance','courtyards_overlap')]
    print(f'结束: 剩余目标类违规 {len(bad)}')

if __name__ == '__main__':
    main()
