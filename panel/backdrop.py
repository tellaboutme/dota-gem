"""The own background of Dota's main menu: a photo or a video of the user. The file is chosen in a normal system window, a copy that Dota can show is made of it
(photo: JPEG; video: WebM without sound, at most 1080p, 30 frames, one minute), and the mod takes it from the service at once: no build, no restart. The user's own file is only read."""
import functools, io, os, re, shutil, subprocess, sys, threading
from PIL import Image, ImageOps

DIM, KEEP, SECONDS = (0, 20, 40, 60), 4, 60                      # darkness in percent; how many backgrounds stay to choose from; the longest video
PHOTO, VIDEO = "jpg jpeg png webp bmp tif tiff avif".split(), "mp4 webm mkv mov avi m4v gif".split()
QUIET = {"creationflags": 0x08000000} if sys.platform == "win32" else {}


def chooser(folder):
    """The command that opens the system's window for a file and prints its path."""
    ext = PHOTO + VIDEO
    if sys.platform == "win32":
        return ["powershell", "-NoProfile", "-STA", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;Add-Type -A System.Windows.Forms;$d=New-Object Windows.Forms.OpenFileDialog;$d.Filter='Photo, video|" + ";".join("*." + e for e in ext)
                + "';if($d.ShowDialog((New-Object Windows.Forms.Form -Property @{TopMost=$true})) -eq 'OK'){$d.FileName}"]
    if sys.platform == "darwin":
        return ["osascript", "-e", 'tell app "System Events" to activate', "-e", 'tell app "System Events" to POSIX path of (choose file)']
    return ["zenity", "--file-selection", "--title=Gem", f"--filename={folder}/", "--file-filter=Фото и видео | " + " ".join(f"*.{x}" for e in ext for x in (e, e.upper()))]


class Backdrop:
    def __init__(self, home, changed=lambda: None, log=lambda *a, **k: None):
        self.dir, self.changed, self.log = os.path.join(home, "background"), changed, log
        self.state, self.done, self.window = "", 0, None                      # state: "" | pick | work | an error to show; done: percent of the video
        self.screen = 1920, 1080                                              # the window of the game; the mod tells it with every photo it takes

    def file(self, n):
        """(path, is it a video) of background n, or None."""
        return next(((p, v) for v, e in enumerate(("jpg", "webm")) if os.path.exists(p := os.path.join(self.dir, f"{n}.{e}"))), None) if n else None

    def all(self):
        """Numbers of the ready backgrounds, the newest first."""
        try: return sorted((int(m[1]) for f in os.listdir(self.dir) if (m := re.fullmatch(r"(\d+)\.(jpg|webm)", f))), reverse=True)
        except OSError: return []

    def look(self): return self.state, self.done, self.screen, tuple(self.all())

    def poor(self, n):
        """(width, height) of photo n if it has to be stretched to fill the screen, so it looks blurry; else None."""
        f = self.file(n)
        if not f or f[1]: return None
        with Image.open(f[0]) as im: w, h = im.size
        return (w, h) if max(self.screen[0] / w, self.screen[1] / h) > 1.1 else None

    def pick(self, use):
        """Opens the window for a file; use(number) is called when the background is ready."""
        if self.state == "work": return
        if self.window and self.window.poll() is None: self.window.terminate()      # a second click: the first window may be lost behind the game
        threading.Thread(target=self._pick, args=(use,), daemon=True).start()

    def _pick(self, use):
        last = os.path.join(self.dir, "folder")
        try: folder = open(last, encoding="utf-8").read()
        except OSError: folder = ""
        folder = next((f for f in (folder, os.path.expanduser("~/Pictures")) if f and os.path.isdir(f)), os.path.expanduser("~"))
        self.say("pick")
        try: w = self.window = subprocess.Popen(chooser(folder), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, **QUIET)
        except OSError: return self.say("no window")
        path = w.communicate()[0].decode("utf-8", "surrogateescape").strip("\r\n")
        if w is not self.window: return                                       # another window took over
        if not path: return self.say("")
        self.take(path, use)
        if self.state == "":
            with open(last, "w", encoding="utf-8", errors="surrogateescape") as f: f.write(os.path.dirname(path))

    def say(self, state, done=0):
        self.state, self.done = state, done; self.changed()

    def take(self, path, use):
        """Makes the copy for Dota. The number of the background is new each time, so the mod never shows an old picture."""
        self.say("work"); os.makedirs(self.dir, exist_ok=True); n = max(self.all() + [0]) + 1; ext = path.rsplit(".", 1)[-1].lower(); tmp = os.path.join(self.dir, "new")
        try:
            if ext in VIDEO: self.video(path, tmp + ".webm"); made = "webm"
            else:
                with Image.open(path) as im:
                    im = ImageOps.exif_transpose(im)
                    if im.mode != "RGB": im = Image.alpha_composite(Image.new("RGBA", im.size, (0, 0, 0, 255)), im.convert("RGBA")).convert("RGB")
                    im.thumbnail((3840, 3840), Image.LANCZOS); im.save(tmp + ".jpg", quality=95, subsampling=0); made = "jpg"
                ImageOps.fit(im, (960, 540), Image.LANCZOS).save(tmp + ".png")
        except FileNotFoundError: return self.fail("no ffmpeg" if ext in VIDEO and not shutil.which("ffmpeg") else "bad file")
        except Exception as e: self.log("background", error=type(e).__name__); return self.fail("bad file")
        os.replace(tmp + ".png", os.path.join(self.dir, f"{n}.png")); os.replace(f"{tmp}.{made}", os.path.join(self.dir, f"{n}.{made}")); cover.cache_clear()
        use(n); self.log("background", video=made == "webm", mb=round(os.path.getsize(self.file(n)[0]) / 1e6, 1)); self.say("")

    def fail(self, why):
        for e in ("jpg", "webm", "png"):
            try: os.remove(os.path.join(self.dir, "new." + e))
            except OSError: pass
        self.say(why)

    def video(self, src, out):
        ff = ["ffmpeg", "-v", "error", "-nostdin", "-y"]; crop = "crop='trunc(min(iw,ih*16/9)/2)*2':'trunc(min(ih,iw*9/16)/2)*2'"
        told = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True, **QUIET).stdout.strip()
        try: long = min(SECONDS, float(told))
        except ValueError: long = SECONDS
        cpu = max(2, (os.cpu_count() or 4) // 2)
        p = subprocess.Popen(ff + ["-t", str(SECONDS), "-i", src, "-map", "0:v:0", "-an", "-sn", "-vf", crop + ",scale='min(1920,iw)':-2:flags=lanczos", "-fpsmax", "30", "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-crf", "26", "-b:v", "10M", "-g", "90",
                             "-deadline", "realtime", "-cpu-used", "6", "-row-mt", "1", "-tile-columns", "2", "-threads", str(cpu), "-progress", "pipe:1", out], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, **QUIET, **({} if QUIET else {"preexec_fn": lambda: os.nice(10)}))
        for line in p.stdout:
            if (m := re.match(r"out_time_us=(\d+)", line)) and (now := min(99, int(int(m[1]) / 1e4 / long))) >= self.done + 4: self.say("work", now)
        if p.wait(): raise ValueError("ffmpeg")
        subprocess.run(ff + ["-ss", str(min(1, long / 3)), "-i", out, "-frames:v", "1", "-vf", "scale=960:540", out[:-5] + ".png"], check=True, **QUIET)

    def tidy(self, now):
        """Only the newest few stay, and always the one in use."""
        for n in [n for n in self.all() if n != now][KEEP - 1:]:
            for e in ("jpg", "webm", "png"):
                try: os.remove(os.path.join(self.dir, f"{n}.{e}"))
                except OSError: pass

    def shown(self): return self.all()[:KEEP]

    def small(self, n):
        try: return thumb(os.path.join(self.dir, f"{n}.png"))
        except OSError: return None


@functools.lru_cache(8)
def thumb(path):
    with Image.open(path) as im: return im.convert("RGBA")


@functools.lru_cache(2)
def cover(path, w, h):
    """The photo cut to the window of the game, pixel for pixel: Dota does not have to scale it."""
    with Image.open(path) as im: b = io.BytesIO(); ImageOps.fit(im.convert("RGB"), (w, h), Image.LANCZOS).save(b, "JPEG", quality=95, subsampling=0)
    return b.getvalue()
