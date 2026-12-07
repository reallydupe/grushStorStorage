# AI GENERATED (CLAUDE) APP

import io
import queue
import re
import threading
import urllib.request
import tkinter as tk

import customtkinter as ctk
from PIL import Image

# ----------------------------------------------------------------------
# Optional dependencies (the app shows a message instead of crashing)
#   pip install yt-dlp python-vlc
#   + VLC installed (64-bit VLC for 64-bit Python)
# ----------------------------------------------------------------------
try:
    import yt_dlp
except Exception:
    yt_dlp = None

try:
    import vlc
    vlcError = None
except Exception as _e:
    vlc = None
    vlcError = str(_e)


def AppIdenf():
    return True  # if hidden from desktop should be False, currently unused


class App:

    AppName = "YouTube"
    appVer = "1.1"

    placementCoords = (0, 0)  # if needed you can offset
    roost = None

    # state
    vlcInstance = None
    player = None
    volApplied = False
    uiQueue = queue.Queue()
    searchId = 0
    currentId = None
    rows = []
    thumbs = []  # keep references so images don't get garbage collected

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def fmtTime(seconds):
        try:
            seconds = int(seconds)
        except (TypeError, ValueError):
            return "--:--"
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

    # matches watch?v=, youtu.be/, shorts/, embed/, live/ (also m., music., www.)
    linkRe = re.compile(
        r"(?:youtube\.com/(?:watch\?(?:[^#\s]*&)?v=|shorts/|embed/|live/|v/)|youtu\.be/)"
        r"([A-Za-z0-9_-]{11})"
    )

    @staticmethod
    def parseLink(text):
        """Return the 11-character video id if text is a YouTube link, else None."""
        m = App.linkRe.search(text)
        return m.group(1) if m else None

    @staticmethod
    def showSearch():
        App.playerView.place_forget()
        App.searchView.place(x=0, y=0)

    @staticmethod
    def showPlayer():
        App.searchView.place_forget()
        App.playerView.place(x=0, y=0)
        App.playerView.update_idletasks()

    # ------------------------------------------------------------------
    # search
    # ------------------------------------------------------------------
    @staticmethod
    def clearResults():
        for child in App.resultsFrame.winfo_children():
            child.destroy()
        App.rows = []
        App.thumbs = []

    @staticmethod
    def search():
        query = App.entry.get().strip()
        if not query:
            return
        if yt_dlp is None:
            App.status.configure(text="yt-dlp is missing: pip install yt-dlp")
            return

        # a pasted YouTube link opens the video directly instead of searching
        linkId = App.parseLink(query)
        if linkId:
            App.openVideo({"id": linkId, "title": "Loading...", "channel": ""})
            return

        App.searchId += 1
        sid = App.searchId
        App.status.configure(text="Searching...")
        App.clearResults()
        threading.Thread(target=App._searchWorker, args=(query, sid), daemon=True).start()

    @staticmethod
    def _searchWorker(query, sid):
        try:
            opts = {
                "quiet": True,
                "no_warnings": True,
                "extract_flat": True,
                "skip_download": True,
            }
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"ytsearch12:{query}", download=False)

            results = []
            for e in (info.get("entries") or []):
                if not e or len(str(e.get("id", ""))) != 11:
                    continue  # skip channels / playlists
                results.append({
                    "id": e["id"],
                    "title": e.get("title") or "Untitled",
                    "channel": e.get("channel") or e.get("uploader") or "Unknown",
                    "duration": e.get("duration"),
                })
            App.uiQueue.put(("results", sid, results))

            for i, r in enumerate(results):
                if sid != App.searchId:
                    return  # a newer search replaced this one
                try:
                    req = urllib.request.Request(
                        f"https://i.ytimg.com/vi/{r['id']}/mqdefault.jpg",
                        headers={"User-Agent": "Mozilla/5.0"},
                    )
                    data = urllib.request.urlopen(req, timeout=8).read()
                    App.uiQueue.put(("thumb", sid, i, data))
                except Exception:
                    pass
        except Exception as ex:
            App.uiQueue.put(("error", sid, str(ex)))

    # ------------------------------------------------------------------
    # playback
    # ------------------------------------------------------------------
    @staticmethod
    def openVideo(video):
        if vlc is None:
            App.status.configure(text="python-vlc / VLC not available (see notes)")
            return
        App.currentId = video["id"]
        App.vidTitle.configure(text=video["title"])
        App.vidChannel.configure(text=video["channel"])
        App.playStatus.configure(text="Loading...")
        App.seekSlider.set(0)
        App.timeLbl.configure(text="0:00 / --:--")
        App.showPlayer()
        threading.Thread(target=App._resolveWorker, args=(video,), daemon=True).start()

    @staticmethod
    def _resolveWorker(video):
        try:
            opts = {
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                # 1) progressive stream (video+audio in one file) if YouTube still offers one
                # 2) otherwise separate video + audio, played together via VLC's input-slave
                "format": "best[height<=720][vcodec!=none][acodec!=none]"
                          "/bv*[height<=720]+ba/b[height<=720]/b",
            }
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(
                    "https://www.youtube.com/watch?v=" + video["id"], download=False
                )
            url = None
            audioUrl = None
            reqs = info.get("requested_formats")
            if reqs:
                videoFmt = None
                audioFmt = None
                for f in reqs:
                    hasVideo = f.get("vcodec") not in (None, "none")
                    hasAudio = f.get("acodec") not in (None, "none")
                    if hasVideo and videoFmt is None:
                        videoFmt = f
                    elif hasAudio and not hasVideo:
                        audioFmt = f
                videoFmt = videoFmt or reqs[0]
                url = videoFmt.get("url")
                # only attach a separate audio track if the video stream has none of its own
                if videoFmt.get("acodec") in (None, "none") and audioFmt:
                    audioUrl = audioFmt.get("url")
            else:
                url = info.get("url")
            if not url:
                raise RuntimeError("No playable stream found")
            App.uiQueue.put((
                "play", video["id"], url, audioUrl,
                info.get("title") or video["title"],
                info.get("channel") or info.get("uploader") or video["channel"],
            ))
        except Exception as ex:
            App.uiQueue.put(("playError", video["id"], str(ex)))

    @staticmethod
    def _startPlayback(url, audioUrl=None):
        try:
            if App.player is None:
                App.vlcInstance = vlc.Instance("--no-video-title-show", "--quiet")
                App.player = App.vlcInstance.media_player_new()
                # embed the video into our tk frame (Windows)
                App.player.set_hwnd(int(App.videoFrame.winfo_id()))
                # let tk keep the mouse/keyboard instead of VLC's video window
                App.player.video_set_mouse_input(False)
                App.player.video_set_key_input(False)

            media = App.vlcInstance.media_new(url)
            if audioUrl:
                # play the separate audio stream in sync with the video
                media.add_option(f":input-slave={audioUrl}")
            App.player.set_media(media)
            App.volApplied = False
            App.player.play()
            App.playStatus.configure(text="")
        except Exception as ex:
            App.playStatus.configure(text=f"Player error: {ex}")

    @staticmethod
    def togglePause():
        if App.player is None:
            return
        try:
            state = App.player.get_state()
            if state in (vlc.State.Ended, vlc.State.Stopped):
                App.player.stop()
                App.player.play()
                App.volApplied = False
            else:
                App.player.pause()  # toggles
        except Exception:
            pass

    @staticmethod
    def onSeek(value):
        if App.player is None:
            return
        try:
            App.player.set_time(int(float(value) * 1000))
        except Exception:
            pass

    @staticmethod
    def onVolume(value):
        if App.player is None:
            return
        try:
            App.player.audio_set_volume(int(float(value)))
        except Exception:
            pass

    @staticmethod
    def back():
        App.currentId = None
        if App.player is not None:
            try:
                App.player.stop()
            except Exception:
                pass
        App.showSearch()

    @staticmethod
    def shutdown():
        """Call this when the OS closes the app / exits (optional)."""
        try:
            if App.player is not None:
                App.player.stop()
                App.player.release()
            if App.vlcInstance is not None:
                App.vlcInstance.release()
        except Exception:
            pass
        App.player = None
        App.vlcInstance = None

    @staticmethod
    def updatePlayback():
        if App.player is None or App.currentId is None:
            return
        try:
            state = App.player.get_state()
            posMs = App.player.get_time()
            durMs = App.player.get_length()
        except Exception:
            return

        # VLC ignores volume until playback has actually started
        if state == vlc.State.Playing and not App.volApplied:
            App.player.audio_set_volume(int(App.volSlider.get()))
            App.volApplied = True

        pos = posMs / 1000 if posMs and posMs > 0 else 0
        dur = durMs / 1000 if durMs and durMs > 0 else 0

        if dur:
            App.seekSlider.configure(to=max(dur, 1.0))
            App.seekSlider.set(min(pos, dur))
        App.timeLbl.configure(
            text=f"{App.fmtTime(pos)} / {App.fmtTime(dur) if dur else '--:--'}"
        )
        App.playBtn.configure(text="⏸ Pause" if state == vlc.State.Playing else "▶ Play")

        if state == vlc.State.Error:
            App.playStatus.configure(text="VLC couldn't play this stream")

    # ------------------------------------------------------------------
    # UI thread message pump (worker threads never touch widgets)
    # ------------------------------------------------------------------
    @staticmethod
    def handle(msg):
        kind = msg[0]

        if kind == "results":
            _, sid, results = msg
            if sid != App.searchId:
                return
            App.status.configure(text="" if results else "No results")
            for r in results:
                title = r["title"]
                if len(title) > 46:
                    title = title[:45] + "…"
                text = f"{title}\n{r['channel']}  ·  {App.fmtTime(r['duration'])}"
                btn = ctk.CTkButton(
                    App.resultsFrame,
                    text=text,
                    width=400,
                    height=66,
                    anchor="w",
                    compound="left",
                    fg_color="transparent",
                    hover_color=("gray80", "gray25"),
                    text_color=("gray10", "gray90"),
                    font=ctk.CTkFont(size=13),
                    command=lambda r=r: App.openVideo(r),
                )
                btn.pack(fill="x", pady=2)
                App.rows.append(btn)

        elif kind == "thumb":
            _, sid, index, data = msg
            if sid != App.searchId or index >= len(App.rows):
                return
            img = Image.open(io.BytesIO(data)).convert("RGB")
            ctkImg = ctk.CTkImage(light_image=img, dark_image=img, size=(96, 54))
            App.thumbs.append(ctkImg)
            App.rows[index].configure(image=ctkImg)

        elif kind == "error":
            _, sid, err = msg
            if sid == App.searchId:
                App.status.configure(text=f"Error: {err[:80]}")

        elif kind == "play":
            _, vid, url, audioUrl, title, channel = msg
            if vid == App.currentId:
                App.vidTitle.configure(text=title)
                App.vidChannel.configure(text=channel)
                App._startPlayback(url, audioUrl)

        elif kind == "playError":
            _, vid, err = msg
            if vid == App.currentId:
                App.playStatus.configure(text=f"Couldn't load video: {err[:70]}")

    @staticmethod
    def poll():
        try:
            while True:
                App.handle(App.uiQueue.get_nowait())
        except queue.Empty:
            pass
        except Exception:
            pass  # never let the pump die
        App.updatePlayback()
        App.appFrame.after(200, App.poll)

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    appFrame = ctk.CTkFrame(roost, width=480, height=640)  # main app frame

    # ---- search view ----
    searchView = ctk.CTkFrame(appFrame, width=480, height=640, fg_color="transparent")

    entry = ctk.CTkEntry(searchView, width=340, height=40, placeholder_text="Search or paste a YouTube link...")
    entry.place(x=15, y=15)
    entry.bind("<Return>", lambda e: App.search())

    searchBtn = ctk.CTkButton(searchView, width=100, height=40, text="Search",
                              command=lambda: App.search())
    searchBtn.place(x=365, y=15)

    status = ctk.CTkLabel(searchView, text="", text_color="gray", width=450, anchor="w")
    status.place(x=15, y=62)

    resultsFrame = ctk.CTkScrollableFrame(searchView, width=430, height=520)
    resultsFrame.place(x=10, y=92)

    # ---- player view ----
    playerView = ctk.CTkFrame(appFrame, width=480, height=640, fg_color="transparent")

    backBtn = ctk.CTkButton(playerView, width=80, height=34, text="‹ Back",
                            command=lambda: App.back())
    backBtn.place(x=10, y=10)

    videoFrame = tk.Frame(playerView, width=480, height=270, bg="black")
    videoFrame.place(x=0, y=55)

    vidTitle = ctk.CTkLabel(playerView, text="", width=450, height=50, wraplength=450,
                            anchor="w", justify="left",
                            font=ctk.CTkFont(size=16, weight="bold"))
    vidTitle.place(x=15, y=335)

    vidChannel = ctk.CTkLabel(playerView, text="", width=450, anchor="w", text_color="gray")
    vidChannel.place(x=15, y=390)

    seekSlider = ctk.CTkSlider(playerView, width=440, from_=0, to=1,
                               command=lambda v: App.onSeek(v))
    seekSlider.set(0)
    seekSlider.place(x=20, y=430)

    timeLbl = ctk.CTkLabel(playerView, text="0:00 / --:--", text_color="gray")
    timeLbl.place(x=20, y=450)

    playBtn = ctk.CTkButton(playerView, width=110, height=40, text="⏸ Pause",
                            command=lambda: App.togglePause())
    playBtn.place(x=20, y=490)

    volLbl = ctk.CTkLabel(playerView, text="Volume")
    volLbl.place(x=170, y=498)

    volSlider = ctk.CTkSlider(playerView, width=200, from_=0, to=100,
                              command=lambda v: App.onVolume(v))
    volSlider.set(70)
    volSlider.place(x=240, y=504)

    playStatus = ctk.CTkLabel(playerView, text="", text_color="gray", width=450, anchor="w")
    playStatus.place(x=15, y=545)


# show the search view first and start the UI message pump
App.searchView.place(x=0, y=0)
if vlc is None:
    App.status.configure(text="Playback unavailable: " + (vlcError or "python-vlc missing")[:60])
elif yt_dlp is None:
    App.status.configure(text="yt-dlp is missing: pip install yt-dlp")
App.poll()