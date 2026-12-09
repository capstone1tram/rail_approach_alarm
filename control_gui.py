#!/usr/bin/env python3
# 열차 접근 경보 제어판 (tkinter, 추가 설치 없음)
#   왼쪽: 카메라 화면 (ROI·기차 상자·초점 선명도 포함, ROI를 마우스로 그릴 수 있음)
#   오른쪽: 설정 묶음(presets/*.json) + 경보 설정 + 카메라 켜기 / 경보 시작·정지 / 녹화 / 모두 끄기
#   실행: ~/Desktop/new_train_capture/gui.sh  (바탕화면 '열차경보_제어판' 아이콘)
#   송신기는 --gui-dir 모드로 띄움: 화면은 /dev/shm/railcam/view.ppm, 상태는 status.json, 명령은 cmd 파일
import json, os, queue, re, shlex, subprocess, threading, time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, font as tkfont

BASE = os.path.dirname(os.path.abspath(__file__))
PI = os.path.join(BASE, 'pi')
PRESETS = os.path.join(BASE, 'presets')
LAST = os.path.join(PRESETS, '.last')
GDIR = '/dev/shm/railcam'                              # 송신기 ↔ 제어판 주고받는 곳 (메모리)
FW, FH = 2028, 1520                                    # 카메라 원본 크기
VW, VH = 912, 684                                      # 화면 크기 (송신기 VIEW_W/H와 같음)
SC = VW / FW

MAIN_FIELDS = [                                        # 늘 보이는 설정
    ('A', '넓이 문턱 A (px)', float, 'ROI 안 움직임 넓이가 이 값을 넘으면 경보. 오경보가 많으면 올림'),
    ('T', '흐름 문턱 T (px/s)', float, '이보다 빠르게 움직인 픽셀만 셈. 2 = 안전형'),
    ('screen_demo', '모니터 시연 모드', bool, '켜면 TV·노트북 상자 안 움직임을 지우지 않음 (모니터에 영상 틀어 시연할 때만, 실제 선로에선 끔)'),
    ('record_frames', '녹화할 때 원본 프레임도 저장', bool, '녹화 버튼을 누르면 화면 mp4와 함께 원본 JPEG도 ~/railcam/recordings 에 저장 (나중에 X5에서 다시 돌려 볼 수 있음, 용량 큼)'),
]
ADV_FIELDS = [                                         # 고급 (접혀 있음)
    ('exposure_ms', '노출 (ms)', float, '송신기가 고정하는 노출 시간. 자동 노출이면 하늘이 날아가 오경보 → 30 ms 고정 권장'),
    ('gain', '게인', float, '아날로그 게인 고정값'),
    ('hz', '초당 장수', float, '파이→X5 초당 프레임 수 (판정은 5 기준)'),
    ('quality', 'JPEG 화질', int, '1~100'),
    ('pwc_scale', 'PWC 보정값', float, '광학흐름 단위 보정 (기차 영상에서 잰 3.81이 정상)'),
    ('buzzer_pin', '부저 GPIO', int, 'BCM 번호, -1 = 안 씀'),
    ('led_pin', 'LED GPIO', int, 'BCM 번호, -1 = 안 씀'),
]
CAM_KEYS = ('exposure_ms', 'gain', 'hz', 'quality', 'buzzer_pin', 'led_pin')   # 바뀌면 카메라를 다시 켜야 하는 값
DEFAULT = dict(name='새 설정', memo='', exposure_ms=30.0, gain=1.87, A=8800, T=2.0, screen_demo=False,
               roi=[960, 685, 1120, 805], pwc_scale=3.8148868635981183, hz=5.0, quality=90,
               record_frames=True, buzzer_pin=-1, led_pin=-1)


def sh(cmd, timeout=15):
    try: return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout).stdout
    except Exception: return ''


class App:
    def __init__(self, root):
        self.root = root; root.title('열차 접근 경보 제어판')
        for f in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont', 'TkHeadingFont'):
            try: tkfont.nametofont(f).configure(family='Noto Sans CJK KR', size=11)
            except tk.TclError: pass
        self.q = queue.Queue(); self.busy = False; self.vars = {}
        self.state = {'sender': False, 'alarm': False, 'count': 0}
        self.cam_params = None                         # 카메라를 켤 때 쓴 값
        self.view_mtime = 0; self.photo = None; self.gst = {}
        self.draw = None                               # ROI 그리기 상태
        self.build(); self.refresh_presets()
        last = open(LAST).read().strip() if os.path.exists(LAST) else 'simulation'
        if last in self.preset_files: self.preset.set(last); self.load()
        else: self.set_values(DEFAULT)
        self.root.after(100, self.pump); self.root.after(200, self.tick_view)
        threading.Thread(target=self.poll_loop, daemon=True).start()
        root.protocol('WM_DELETE_WINDOW', self.on_close)

    # ================= 화면 구성 =================
    def build(self):
        r = self.root; pad = dict(padx=6, pady=3)
        left = ttk.Frame(r); left.pack(side='left', fill='y', padx=6, pady=6)
        self.cv = tk.Canvas(left, width=VW, height=VH, bg='#222', highlightthickness=0); self.cv.pack()
        self.cv_img = self.cv.create_image(0, 0, anchor='nw')
        self.cv_msg = self.cv.create_text(VW // 2, VH // 2, text='카메라 꺼짐\n\n오른쪽 "카메라 켜기" 또는 "경보 시작"', fill='#aaa',
                                          font=('Noto Sans CJK KR', 16), justify='center')
        self.cv_roi = self.cv.create_rectangle(0, 0, 0, 0, outline='#0ff', dash=(6, 4), width=2)
        self.cv_draw = self.cv.create_rectangle(0, 0, 0, 0, outline='#f0f', width=2, state='hidden')
        for ev, fn in (('<ButtonPress-1>', self.d_press), ('<B1-Motion>', self.d_move), ('<ButtonRelease-1>', self.d_release)):
            self.cv.bind(ev, fn)
        under = ttk.Frame(left); under.pack(fill='x', pady=4)
        self.sharp_lbl = ttk.Label(under, text='초점 선명도: -', font=('Noto Sans CJK KR', 12)); self.sharp_lbl.pack(side='left')
        ttk.Button(under, text='최고값 초기화', command=lambda: self.cmd('reset_best')).pack(side='left', padx=6)
        b = ttk.Button(under, text='색 다시 맞추기', command=lambda: (self.cmd('awb'), self.say('[카메라] 화이트밸런스 다시 맞추는 중 (몇 초)')))
        b.pack(side='left', padx=6)
        self.tip(b, '화면이 파랗거나 누렇게 보일 때 누름. 화이트밸런스만 몇 초 자동으로 맞춘 뒤 다시 고정 (노출·게인은 그대로)')
        self.tip(self.sharp_lbl, '화면 가운데 회색 상자의 선명도. 렌즈 초점링을 돌려 이 값이 가장 크게 되는 곳에 맞춤')
        ttk.Label(under, text='점선(하늘색) = 지금 설정의 ROI', foreground='#088').pack(side='right')

        right = ttk.Frame(r); right.pack(side='left', fill='both', expand=True, padx=6, pady=6)
        top = ttk.Frame(right); top.pack(fill='x', **pad)
        ttk.Label(top, text='설정 묶음').pack(side='left')
        self.preset = ttk.Combobox(top, state='readonly', width=18); self.preset.pack(side='left', padx=4)
        self.preset.bind('<<ComboboxSelected>>', lambda e: self.load())
        for t, c in (('저장', self.save), ('다른 이름으로', self.save_as), ('삭제', self.delete)):
            ttk.Button(top, text=t, command=c).pack(side='left', padx=2)
        self.title_lbl = ttk.Label(right, text='', foreground='#555'); self.title_lbl.pack(fill='x', padx=8)
        m = ttk.Frame(right); m.pack(fill='x', **pad)
        ttk.Label(m, text='메모').pack(side='left'); self.memo = tk.StringVar()
        ttk.Entry(m, textvariable=self.memo).pack(side='left', fill='x', expand=True, padx=4)

        lf = ttk.LabelFrame(right, text='경보 설정'); lf.pack(fill='x', **pad); self.add_fields(lf, MAIN_FIELDS)
        rf = ttk.LabelFrame(right, text='감시 영역 ROI (원본 2028x1520 좌표, 4:3)'); rf.pack(fill='x', **pad)
        row = ttk.Frame(rf); row.pack(fill='x')
        self.roi = []
        for i, n in enumerate(('x1', 'y1', 'x2', 'y2')):
            ttk.Label(row, text=n).pack(side='left', padx=(6 if i else 4, 2)); v = tk.StringVar()
            ttk.Entry(row, textvariable=v, width=6).pack(side='left'); self.roi.append(v)
            v.trace_add('write', lambda *a: self.show_roi())
        row2 = ttk.Frame(rf); row2.pack(fill='x', pady=2)
        self.roi_size = ttk.Label(row2, text=''); self.roi_size.pack(side='left', padx=4)
        self.b_roi = ttk.Button(row2, text='화면에서 ROI 그리기', command=self.roi_mode); self.b_roi.pack(side='right', padx=4)
        self.tip(self.b_roi, '누른 뒤 왼쪽 카메라 화면에서 선로 부분을 드래그. 4:3으로 자동 맞춤')

        self.adv_open = tk.BooleanVar(value=False)
        ttk.Checkbutton(right, text='고급 설정 (노출·게인·전송·보정값·GPIO) 보기', variable=self.adv_open,
                        command=self.toggle_adv).pack(anchor='w', padx=8)
        self.adv = ttk.LabelFrame(right, text='고급 설정 (보통은 건드리지 않음)'); self.add_fields(self.adv, ADV_FIELDS, cols=2)
        self.adv_anchor = ttk.Frame(right); self.adv_anchor.pack(fill='x')

        ctl = ttk.LabelFrame(right, text='실행'); ctl.pack(fill='x', **pad)
        g = ttk.Frame(ctl); g.pack(fill='x', pady=3)
        self.b_cam = ttk.Button(g, text='◎ 카메라 켜기', command=lambda: self.run_bg(self.camera_on))
        self.b_start = ttk.Button(g, text='▶ 경보 시작', command=lambda: self.run_bg(self.alarm_on))
        self.b_astop = ttk.Button(g, text='‖ 경보 정지', command=lambda: self.run_bg(self.alarm_off))
        self.b_rec = tk.Button(g, text='● 녹화 시작', fg='#c00', command=self.toggle_rec, font=('Noto Sans CJK KR', 11, 'bold'))
        self.b_apply = ttk.Button(g, text='↻ 설정 적용', command=lambda: self.run_bg(self.apply))
        self.b_off = ttk.Button(g, text='⏻ 모두 끄기', command=lambda: self.run_bg(self.all_off))
        for i, b in enumerate((self.b_cam, self.b_start, self.b_astop, self.b_rec, self.b_apply, self.b_off)):
            b.grid(row=i // 3, column=i % 3, sticky='ew', padx=3, pady=3); g.columnconfigure(i % 3, weight=1)
        self.tip(self.b_cam, '경보 판정 없이 카메라 화면만 (방향·초점 맞출 때)')
        self.tip(self.b_start, '카메라가 꺼져 있으면 같이 켜고, X5 판정을 시작')
        self.tip(self.b_rec, '화면(ROI·기차 상자 포함)을 mp4로 녹화. 설정에 따라 원본 프레임도 저장')
        self.tip(self.b_apply, '바뀐 설정으로 다시 시작 (경보는 다시 시작, 노출 등이 바뀌었으면 카메라도 다시 켬)')
        self.tip(self.b_off, '경보·카메라·녹화를 모두 끄고 결과를 ~/railcam/results 로 가져옴')
        f2 = ttk.Frame(ctl); f2.pack(fill='x')
        ttk.Button(f2, text='경보 결과 폴더', command=lambda: self.open_dir('~/railcam/results')).pack(side='left', padx=3, pady=2)
        ttk.Button(f2, text='녹화 폴더', command=lambda: self.open_dir(os.path.join(BASE, 'results'))).pack(side='left', padx=3, pady=2)

        self.st_lbl = tk.Label(right, text='상태 확인 중…', font=('Noto Sans CJK KR', 13, 'bold'), anchor='w', justify='left')
        self.st_lbl.pack(fill='x', padx=8, pady=4)
        self.net_lbl = ttk.Label(right, text='', foreground='#555'); self.net_lbl.pack(fill='x', padx=8)
        self.log = tk.Text(right, height=10, width=60, font=('Noto Sans Mono CJK KR', 9), bg='#111', fg='#ddd', state='disabled')
        self.log.pack(fill='both', expand=True, **pad)

    def add_fields(self, parent, fields, cols=1):
        for i, (k, name, typ, hlp) in enumerate(fields):
            rr, cc = i // cols, (i % cols) * 2
            if typ is bool:
                v = tk.BooleanVar(); w = ttk.Checkbutton(parent, text=name, variable=v)
                w.grid(row=rr, column=cc, columnspan=2, sticky='w', padx=4, pady=2)
            else:
                v = tk.StringVar(); ttk.Label(parent, text=name).grid(row=rr, column=cc, sticky='w', padx=4, pady=2)
                w = ttk.Entry(parent, textvariable=v, width=10); w.grid(row=rr, column=cc + 1, sticky='w', padx=4, pady=2)
            self.vars[k] = (v, typ); self.tip(w, hlp)

    def toggle_adv(self):
        if self.adv_open.get(): self.adv.pack(fill='x', padx=6, pady=3, before=self.adv_anchor)
        else: self.adv.pack_forget()

    def tip(self, w, text):
        t = {}
        def show(e):
            t['w'] = tw = tk.Toplevel(w); tw.wm_overrideredirect(True); tw.geometry(f'+{e.x_root + 12}+{e.y_root + 12}')
            tk.Label(tw, text=text, bg='#ffffe0', relief='solid', bd=1, wraplength=360, justify='left').pack()
        def hide(e):
            if t.get('w'): t['w'].destroy(); t['w'] = None
        w.bind('<Enter>', show); w.bind('<Leave>', hide)

    def open_dir(self, p):
        p = os.path.expanduser(p); os.makedirs(p, exist_ok=True); subprocess.Popen(['xdg-open', p])

    def say(self, s): self.q.put(('log', s))

    def pump(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == 'log':
                    self.log.configure(state='normal'); self.log.insert('end', val.rstrip() + '\n')
                    self.log.see('end'); self.log.configure(state='disabled')
                elif kind == 'status': self.state.update(val); self.show_status()
                elif kind == 'buttons': self.show_status()
        except queue.Empty: pass
        self.root.after(150, self.pump)

    # ================= 카메라 화면 =================
    def tick_view(self):                               # 0.2초마다 새 화면이 있으면 그림
        p = os.path.join(GDIR, 'view.ppm')
        try:
            mt = os.path.getmtime(p)
            if mt != self.view_mtime:
                self.view_mtime = mt; self.photo = tk.PhotoImage(file=p); self.cv.itemconfigure(self.cv_img, image=self.photo)
            self.gst = json.load(open(os.path.join(GDIR, 'status.json')))
        except (OSError, tk.TclError, ValueError): pass
        live = self.state['sender'] and time.time() - self.gst.get('t', 0) < 3
        self.cv.itemconfigure(self.cv_msg, state='hidden' if live else 'normal')
        self.cv.itemconfigure(self.cv_img, state='normal' if live else 'hidden')
        if live: self.sharp_lbl.configure(text=f"초점 선명도: {self.gst.get('sharp', 0):.0f}  (최고 {self.gst.get('best', 0):.0f})")
        else: self.sharp_lbl.configure(text='초점 선명도: -')
        rec = live and self.gst.get('vrec')
        self.b_rec.configure(text='■ 녹화 정지' if rec else '● 녹화 시작', bg='#fcc' if rec else self.root.cget('bg'))
        self.root.after(200, self.tick_view)

    def show_roi(self):
        try:
            x1, y1, x2, y2 = [int(v.get()) for v in self.roi]; w, h = x2 - x1, y2 - y1
            self.roi_size.configure(text=f'{w}x{h}px  비율 {w / h:.2f} (4:3 = 1.33)')
            self.cv.coords(self.cv_roi, x1 * SC, y1 * SC, x2 * SC, y2 * SC)
        except Exception: self.roi_size.configure(text='')

    def roi_mode(self):
        if not (self.state['sender'] and time.time() - self.gst.get('t', 0) < 3):
            return messagebox.showinfo('ROI 그리기', '먼저 카메라를 켜세요 (◎ 카메라 켜기)')
        self.draw = {}; self.cv.configure(cursor='crosshair'); self.b_roi.configure(text='드래그하세요… (취소: Esc)')
        self.root.bind('<Escape>', lambda e: self.roi_end())

    def roi_end(self):
        self.draw = None; self.cv.configure(cursor=''); self.b_roi.configure(text='화면에서 ROI 그리기')
        self.cv.itemconfigure(self.cv_draw, state='hidden'); self.root.unbind('<Escape>')

    def d_press(self, e):
        if self.draw is None: return
        self.draw['p'] = (e.x, e.y); self.cv.coords(self.cv_draw, e.x, e.y, e.x, e.y); self.cv.itemconfigure(self.cv_draw, state='normal')

    def d_move(self, e):
        if self.draw and 'p' in self.draw: self.cv.coords(self.cv_draw, *self.draw['p'], e.x, e.y)

    def d_release(self, e):
        if not self.draw or 'p' not in self.draw: return
        (ax, ay), (bx, by) = self.draw['p'], (e.x, e.y); self.roi_end()
        x, y, w, h = min(ax, bx) / SC, min(ay, by) / SC, abs(bx - ax) / SC, abs(by - ay) / SC
        if w < 8 or h < 8: return self.say('[ROI] 너무 작음, 취소')
        cx, cy = x + w / 2, y + h / 2                  # select_roi.py와 같은 규칙: 가운데 유지, 4:3으로 넓힘
        if w / h < 4 / 3: w = h * 4 / 3
        else: h = w * 3 / 4
        roi = [int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2)]
        dx = -min(roi[0], 0) - max(roi[2] - FW, 0); dy = -min(roi[1], 0) - max(roi[3] - FH, 0)   # 화면 밖이면 안으로
        roi = [roi[0] + dx, roi[1] + dy, roi[2] + dx, roi[3] + dy]
        for v, val in zip(self.roi, roi): v.set(str(val))
        self.say(f'[ROI] 새 ROI {roi} — 계속 쓰려면 설정 묶음 "저장"')
        if self.state['alarm'] and messagebox.askyesno('ROI', '경보 판정 중입니다. 새 ROI로 판정을 다시 시작할까요?'):
            self.run_bg(lambda d: (self.alarm_off(d), self.alarm_on(d)))

    # ================= 설정 묶음 =================
    def refresh_presets(self):
        os.makedirs(PRESETS, exist_ok=True)
        self.preset_files = sorted(f[:-5] for f in os.listdir(PRESETS) if f.endswith('.json'))
        self.preset['values'] = self.preset_files

    def set_values(self, d):
        d = {**DEFAULT, **d}
        for k, (v, typ) in self.vars.items(): v.set(d[k] if typ is bool else str(d[k]))
        for v, x in zip(self.roi, d['roi']): v.set(str(x))
        self.memo.set(d.get('memo', '')); self.cur_name = d.get('name', ''); self.title_lbl.configure(text=self.cur_name)

    def get_values(self):
        d = {'name': self.cur_name, 'memo': self.memo.get()}
        for k, (v, typ) in self.vars.items():
            if typ is bool: d[k] = bool(v.get()); continue
            try: d[k] = typ(v.get())
            except ValueError: raise ValueError(f'"{k}" 값이 숫자가 아님: {v.get()!r}')
        try: d['roi'] = [int(v.get()) for v in self.roi]
        except ValueError: raise ValueError('ROI 값은 정수여야 함')
        x1, y1, x2, y2 = d['roi']
        if not (0 <= x1 < x2 <= FW and 0 <= y1 < y2 <= FH): raise ValueError('ROI가 화면(2028x1520) 밖이거나 순서가 틀림')
        if not (0.5 <= d['exposure_ms'] <= 200): raise ValueError('노출은 0.5~200 ms')
        if not (1 <= d['quality'] <= 100): raise ValueError('JPEG 화질은 1~100')
        return d

    def load(self):
        n = self.preset.get()
        try: self.set_values(json.load(open(os.path.join(PRESETS, n + '.json'))))
        except Exception as e: return messagebox.showerror('불러오기 실패', str(e))
        open(LAST, 'w').write(n); self.say(f'[설정] "{n}" 불러옴 (실행 중이면 "설정 적용"을 눌러야 반영)')

    def write(self, fname, d):
        json.dump(d, open(os.path.join(PRESETS, fname + '.json'), 'w'), ensure_ascii=False, indent=2)
        self.refresh_presets(); self.preset.set(fname); open(LAST, 'w').write(fname); self.say(f'[설정] "{fname}" 저장')

    def save(self):
        n = self.preset.get()
        if not n: return self.save_as()
        try: d = self.get_values()
        except ValueError as e: return messagebox.showerror('값 오류', str(e))
        if messagebox.askyesno('저장', f'"{n}" 설정 묶음을 지금 값으로 덮어쓸까요?'): self.write(n, d)

    def save_as(self):
        try: d = self.get_values()
        except ValueError as e: return messagebox.showerror('값 오류', str(e))
        name = simpledialog.askstring('다른 이름으로 저장', '설정 이름 (예: 현장_오후)', parent=self.root)
        if not name: return
        fname = re.sub(r'[^\w가-힣.-]+', '_', name.strip())
        if fname in self.preset_files and not messagebox.askyesno('덮어쓰기', f'"{fname}"이(가) 이미 있음. 덮어쓸까요?'): return
        d['name'] = self.cur_name = name.strip(); self.title_lbl.configure(text=d['name']); self.write(fname, d)

    def delete(self):
        n = self.preset.get()
        if not n or not messagebox.askyesno('삭제', f'"{n}" 설정 묶음을 지울까요?'): return
        os.remove(os.path.join(PRESETS, n + '.json')); self.refresh_presets(); self.preset.set(''); self.say(f'[설정] "{n}" 삭제')

    # ================= 실행 =================
    def run_bg(self, fn):
        if self.busy: return
        try: d = self.get_values()
        except ValueError as e: return messagebox.showerror('값 오류', str(e))
        self.busy = True; self.show_status()
        def job():
            try: fn(d)
            except Exception as e: self.say(f'[오류] {e}')
            finally: self.busy = False; self.poll_once(); self.q.put(('buttons', None))
        threading.Thread(target=job, daemon=True).start()

    def stream(self, cmd):
        self.say(f'$ {cmd}')
        env = dict(os.environ, DISPLAY=os.environ.get('DISPLAY', ':0'), QT_QPA_FONTDIR='/usr/share/fonts/truetype/dejavu')
        p = subprocess.Popen(cmd, shell=True, cwd=PI, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, stdin=subprocess.DEVNULL)
        for line in p.stdout:
            if 'QFont' not in line and 'Qt no longer' not in line: self.say(line)
        return p.wait()

    def cmd(self, c):                                  # 송신기에 명령 보내기
        if not self.state['sender']: return
        with open(os.path.join(GDIR, 'cmd'), 'a') as fp: fp.write(c + '\n')

    def sender_running(self):
        return subprocess.run(['pgrep', '-f', '[p]ython -u pi_camera_sender'], capture_output=True).returncode == 0

    def alarm_running(self):
        return sh("ssh -o ConnectTimeout=3 rdk 'tmux has -t alarm 2>/dev/null && echo yes'").strip() == 'yes'

    def camera_on(self, d):
        if self.sender_running():
            self.say('[카메라] 이미 켜져 있음'); return True
        os.makedirs(GDIR, exist_ok=True)
        for f in ('view.ppm', 'status.json', 'cmd'):
            try: os.remove(os.path.join(GDIR, f))
            except OSError: pass
        a = ['--no-preview', '--gui-dir', GDIR, '--exposure-us', str(int(round(d['exposure_ms'] * 1000))), '--gain', str(d['gain']),
             '--hz', str(d['hz']), '--quality', str(d['quality'])]
        if d['buzzer_pin'] >= 0: a += ['--buzzer-pin', str(d['buzzer_pin'])]
        if d['led_pin'] >= 0: a += ['--led-pin', str(d['led_pin'])]
        self.say(f'[카메라] 켜는 중 (노출 {d["exposure_ms"]} ms, 게인 {d["gain"]})')
        self.stream(f"nohup ./run_sender.sh {' '.join(shlex.quote(x) for x in a)} > sender.log 2>&1 &")
        for _ in range(40):
            time.sleep(0.5)
            log = open(os.path.join(PI, 'sender.log'), errors='ignore').read()
            if 'waiting for RDK' in log: break
            if 'Traceback' in log or not self.sender_running(): break
        for line in log.splitlines():
            if line.startswith(('[CAM]', '[GPIO]', 'Traceback', 'RuntimeError')) or 'Error' in line: self.say(line)
        if 'waiting for RDK' not in log:
            self.say('[카메라] 켜지지 않음 — 위 메시지 확인 (카메라를 다른 프로그램이 쓰는 중일 수 있음)'); return False
        self.cam_params = {k: d[k] for k in CAM_KEYS}; self.state['sender'] = True
        return True

    def push_x5(self, d):
        json.dump({'roi': d['roi']}, open(os.path.join(PI, 'roi.json'), 'w'))
        roi, cal = json.dumps({'roi': d['roi']}), json.dumps({'pwc_scale': d['pwc_scale']})
        rc = subprocess.run(['ssh', 'rdk', f"cd ~/rail_alarm && echo {shlex.quote(roi)} > roi.json && echo {shlex.quote(cal)} > calib.json"],
                            timeout=15).returncode
        if rc: raise RuntimeError('X5에 ROI/보정값을 못 보냄 (랜선·ssh rdk 확인)')

    def alarm_on(self, d):
        if not self.camera_on(d): return
        if self.alarm_running(): self.say('[경보] 이미 실행 중 (바꾼 설정은 "설정 적용")'); return
        self.push_x5(d)
        self.say(f'[경보] 시작: A={d["A"]:g}, T={d["T"]:g}, ROI {d["roi"]}, 모니터 시연 {"켬" if d["screen_demo"] else "끔"}')
        self.stream(f'./alarm_start.sh --A {d["A"]} --T {d["T"]}' + (' --screen-demo' if d['screen_demo'] else ''))

    def alarm_off(self, d=None):
        if not self.alarm_running(): self.say('[경보] 이미 꺼져 있음'); return
        self.stream('./alarm_stop.sh')

    def toggle_rec(self):
        if not self.state['sender']: return messagebox.showinfo('녹화', '먼저 카메라를 켜세요')
        try: d = self.get_values()
        except ValueError as e: return messagebox.showerror('값 오류', str(e))
        if self.gst.get('vrec'):
            self.cmd('rec_off frames_off'); self.say('[녹화] 정지 → 녹화 폴더 / ~/railcam/recordings')
        else:
            self.cmd('rec_on' + (' frames_on' if d['record_frames'] else ''))
            self.say('[녹화] 시작' + (' (원본 프레임 포함)' if d['record_frames'] else ''))

    def apply(self, d):
        cam_changed = self.cam_params is not None and any(self.cam_params[k] != d[k] for k in CAM_KEYS)
        was_alarm = self.alarm_running(); was_cam = self.sender_running()
        if not was_alarm and not was_cam: self.say('[적용] 꺼져 있음 — 다음에 켤 때 지금 값이 쓰임'); return
        if was_alarm: self.stream('./alarm_stop.sh')
        if cam_changed and was_cam:
            self.say('[적용] 카메라 값이 바뀜 → 카메라 다시 켬 (녹화 중이었다면 여기서 끊김)')
            self.stream("pkill -f '[p]ython -u pi_camera_sender'; sleep 1.5"); self.state['sender'] = False
            self.camera_on(d)
        if was_alarm: self.alarm_on(d)
        self.say('[적용] 끝')

    def all_off(self, d=None):
        self.stream('./stop_all.sh'); self.cam_params = None

    # ================= 상태 =================
    def poll_once(self):
        s = self.sender_running()
        out = sh("ssh -o ConnectTimeout=3 rdk 'tmux has -t alarm 2>/dev/null && { echo RUN; d=$(ls -td ~/rail_alarm/runs/live_* | head -1); grep -c \"^\\[ALARM\\]\" $d/run.log; }'")
        a = out.startswith('RUN'); cnt = int(out.split()[1]) if a and len(out.split()) > 1 else 0
        net = ''
        try:
            for line in reversed(open(os.path.join(PI, 'sender.log'), errors='ignore').read().splitlines()[-30:]):
                if line.startswith('[NET] sent'): net = '전송 ' + line[11:]; break
        except OSError: pass
        self.q.put(('status', dict(sender=s, alarm=a, count=cnt, net=net if s and a else '')))

    def poll_loop(self):
        while True:
            if not self.busy: self.poll_once()
            time.sleep(2)

    def show_status(self):
        s, a, cnt = self.state['sender'], self.state['alarm'], self.state['count']
        if self.busy: txt, col = '작업 중…', '#a60'
        elif s and a: txt, col = f'● 경보 판정 중   확정 경보 {cnt}번', '#c00' if cnt else '#080'
        elif s: txt, col = '● 카메라만 켜짐 (경보 판정 꺼짐)', '#06a'
        elif a: txt, col = '● X5 판정만 켜짐 (카메라 꺼짐) → 모두 끄기 권장', '#a60'
        else: txt, col = '○ 모두 꺼짐', '#666'
        if s and self.gst.get('vrec'): txt += '   ● 녹화 중'
        self.st_lbl.configure(text=txt, fg=col); self.net_lbl.configure(text=self.state.get('net', ''))
        b = self.busy
        def en(w, on): w.state(['!disabled'] if on and not b else ['disabled'])
        en(self.b_cam, not s); en(self.b_start, not a); en(self.b_astop, a); en(self.b_apply, s or a); en(self.b_off, s or a)
        self.b_rec.configure(state='normal' if s and not b else 'disabled')

    def on_close(self):
        if (self.state['sender'] or self.state['alarm']) and not self.busy:
            r = messagebox.askyesnocancel('닫기', '카메라/경보가 켜져 있습니다. 모두 끄고 닫을까요?\n(아니요 = 켜 둔 채로 창만 닫기)')
            if r is None: return
            if r:
                self.st_lbl.configure(text='끄는 중…'); self.root.update()
                subprocess.run('./stop_all.sh', shell=True, cwd=PI)
        self.root.destroy()


if __name__ == '__main__':
    root = tk.Tk(); App(root); root.mainloop()
