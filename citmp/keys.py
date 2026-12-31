"""Presses real keys and prints what NVDA says. Runs outside NVDA"""
import ctypes, os, subprocess, sys, time
from ctypes import wintypes
OUT = os.environ["ALTEST_OUT"]
u = ctypes.windll.user32
VK = dict(ctrl=0x11, shift=0x10, alt=0x12, win=0x5B, space=0x20, home=0x24, end=0x23, down=0x28, up=0x26, right=0x27, left=0x25, tab=9, enter=13, esc=0x1B, f4=0x73, f10=0x79, f2=0x71)
EXT = {0x24, 0x23, 0x28, 0x26, 0x27, 0x25, 0x5B}

class KI(ctypes.Structure): _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]
class MI(ctypes.Structure): _fields_ = [("a", wintypes.LONG * 2), ("b", wintypes.DWORD * 3), ("extra", ctypes.c_size_t)]
class U(ctypes.Union): _fields_ = [("ki", KI), ("mi", MI)]
class INPUT(ctypes.Structure): _fields_ = [("type", wintypes.DWORD), ("u", U)]

def ev(vk, up, uni=0):
	i = INPUT(1); i.u.ki = KI(vk, uni or u.MapVirtualKeyW(vk, 0), (2 if up else 0) | (4 if uni else 0) | (1 if vk in EXT else 0), 0, 0)
	u.SendInput(1, ctypes.byref(i), ctypes.sizeof(i))

def press(keys):
	vks = [VK.get(k) or ord(k.upper()) for k in keys.split("+")]
	for v in vks: ev(v, False); time.sleep(0.02)
	for v in reversed(vks): ev(v, True); time.sleep(0.02)

def typeText(t):
	for c in t: ev(0, False, ord(c)); ev(0, True, ord(c)); time.sleep(0.015)

pos = 0
def heard():
	global pos
	with open(os.path.join(OUT, "speech.log"), encoding="utf-8") as f:
		f.seek(pos); t = f.read(); pos = f.tell()
	return [l.split("\t", 1)[1][6:] for l in t.splitlines() if "\tSPEAK " in l]

def show(line): sys.stdout.buffer.write((line + "\n").encode("utf-8")); sys.stdout.flush()

WAIT = float(os.environ.get('ALTEST_WAIT', 1.3))
def step(name, keys, wait=None, times=1):
	wait = max(wait or 0, WAIT)
	heard()
	for i in range(times): press(keys); time.sleep(0.08)
	time.sleep(wait); show(f"KEY {name:34} [{keys}] -> {heard()}")

def front(title, tries=40):
	for i in range(tries):
		h = u.GetForegroundWindow(); b = ctypes.create_unicode_buffer(300); u.GetWindowTextW(h, b, 300)
		if title.lower() in b.value.lower(): return True
		found = []
		@ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
		def cb(h, l):
			b = ctypes.create_unicode_buffer(300); u.GetWindowTextW(h, b, 300)
			if u.IsWindowVisible(h) and title.lower() in b.value.lower(): found.append(h)
			return True
		u.EnumWindows(cb, 0)
		if found: ev(0x12, False); ev(0x12, True); u.SetForegroundWindow(found[0])
		time.sleep(0.5)
	show(f"NOFRONT {title}: {b.value!r}"); return False

def clip(text=None):
	"""Empties the clipboard or puts a text there"""
	k = ctypes.windll.kernel32; k.GlobalAlloc.restype = ctypes.c_void_p; k.GlobalLock.restype = ctypes.c_void_p
	k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]; u.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
	for i in range(20):
		if u.OpenClipboard(None): break
		time.sleep(0.05)
	u.EmptyClipboard()
	if text is not None:
		data = (text + "\0").encode("utf-16-le"); h = k.GlobalAlloc(2, len(data)); ctypes.memmove(k.GlobalLock(h), data, len(data)); k.GlobalUnlock(h)
		u.SetClipboardData(13, h)
	u.CloseClipboard()

for i in range(120):
	try:
		if "KEYSREADY" in open(os.path.join(OUT, "speech.log"), encoding="utf-8").read(): break
	except OSError: pass
	time.sleep(1)

def ask(cmd, wait=0.5):
	heard()
	f = os.path.join(OUT, "ask"); open(f + ".x", "w").write(cmd); os.replace(f + ".x", f)
	for i in range(400):
		time.sleep(0.1)
		if not os.path.exists(f): break
	time.sleep(wait)
	with open(os.path.join(OUT, "speech.log"), encoding="utf-8") as g: g.seek(pos); t = g.read()
	for l in t.splitlines():
		l = l.split("\t", 1)[-1]
		if l.startswith(("STATE", "LISTS", "RING", "ERROR")): show(l)
	show(f"ASK {cmd} -> {heard()}")

def toKannada():
	if os.environ.get("ALTEST_LANG") != "kn": return step("to Kannada", "k")
	heard(); typeText("ಕನ್ನಡ"); time.sleep(3); show(f"KEY typed Kannada -> {heard()}")

if sys.argv[1] == "2":
	show("SECTION after NVDA restarts"); ask("state"); ask("lists"); sys.exit()
show("SECTION before (settings of the old version)"); ask("state"); ask("lists")
show("SECTION the window"); ask("open", 4)
for i in range(4): step("next language", "down")
step("last", "end"); step("first", "home")
step("tab: default check box", "tab"); step("clear it", "space"); step("back to the list", "shift+tab")
toKannada()
step("default check box", "tab"); step("make it default", "space"); step("back", "shift+tab"); step("English again", "home")
step("check box of English", "tab"); step("make English default", "space")
step("synthesizers", "tab")
for i in range(3): step("next synthesizer", "down")
ask("state")
step("first synthesizer", "home"); ask("state")
step("next", "down"); step("voice button", "tab"); step("open the voice window", "space", 5)
step("voices", "down"); step("voices", "up"); step("next control", "tab"); step("next control", "tab"); step("change it", "right", times=3); step("OK", "enter", 3)
ask("state")
step("synthesizers", "shift+tab"); step("another synthesizer", "down"); ask("state"); step("and back", "up"); ask("state")
for i in range(12): step("control", "tab")
step("list", "tab")
step("list: first", "home"); toKannada(); step("check box", "tab"); step("synthesizer", "tab"); step("voice button", "tab"); step("window", "space", 5)
step("voice list", "down"); step("variant", "tab"); step("first variant", "home"); step("next variant", "down"); step("first", "home"); step("OK", "enter", 3); step("OK of the main window", "enter", 3)
ask("state"); ask("lists"); ask("ring")
show("SECTION cancel"); ask("open", 4); step("check box", "tab"); step("synthesizer", "tab"); step("last", "end"); step("cancel", "esc", 3); ask("state")
ask("save", 2)
