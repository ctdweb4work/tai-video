"""
Tải Video - Backend API
FastAPI + yt-dlp: lấy thông tin & tải MP3/MP4 từ YouTube, Facebook, TikTok, Instagram...
"""
import os
import glob
import shutil
import tempfile
import re
from typing import Optional

import yt_dlp
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
from pydantic import BaseModel

app = FastAPI(title="Tải Video API")

# Thư mục static (frontend PWA) nằm cạnh backend/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")

# Giới hạn thời lượng để tránh treo free tier (giây). 0 = không giới hạn.
MAX_DURATION = int(os.environ.get("MAX_DURATION", "5400"))  # 90 phút


class InfoRequest(BaseModel):
    url: str


def _clean_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="Chưa nhập đường link.")
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    return url


def _base_ydl_opts() -> dict:
    return {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "nocheckcertificate": True,
        # Giả lập trình duyệt để giảm bị chặn
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0 Safari/537.36"
            )
        },
    }


@app.post("/api/info")
def get_info(req: InfoRequest):
    url = _clean_url(req.url)
    opts = _base_ydl_opts()
    opts["skip_download"] = True
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            data = ydl.extract_info(url, download=False)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Không lấy được thông tin: {_short_err(e)}")

    if data is None:
        raise HTTPException(status_code=400, detail="Không tìm thấy video ở link này.")

    # Nếu là playlist, lấy phần tử đầu
    if data.get("_type") == "playlist" and data.get("entries"):
        data = data["entries"][0]

    # Tập hợp các độ phân giải có sẵn (cho video)
    heights = set()
    for f in data.get("formats", []) or []:
        h = f.get("height")
        if h and f.get("vcodec") not in (None, "none"):
            heights.add(int(h))
    heights = sorted(heights, reverse=True)

    duration = data.get("duration")
    return {
        "title": data.get("title") or "video",
        "thumbnail": data.get("thumbnail"),
        "duration": duration,
        "duration_text": _fmt_duration(duration),
        "uploader": data.get("uploader") or data.get("channel") or data.get("uploader_id"),
        "extractor": data.get("extractor_key") or data.get("extractor"),
        "heights": heights,
        "webpage_url": data.get("webpage_url") or url,
    }


@app.get("/api/download")
def download(
    url: str = Query(...),
    mode: str = Query("mp4", pattern="^(mp3|mp4)$"),
    quality: str = Query("720"),
):
    url = _clean_url(url)

    # Kiểm tra thời lượng trước khi tải
    if MAX_DURATION > 0:
        try:
            probe_opts = _base_ydl_opts()
            probe_opts["skip_download"] = True
            with yt_dlp.YoutubeDL(probe_opts) as ydl:
                pinfo = ydl.extract_info(url, download=False)
            dur = (pinfo or {}).get("duration") or 0
            if dur and dur > MAX_DURATION:
                raise HTTPException(
                    status_code=400,
                    detail=f"Video dài {_fmt_duration(dur)} vượt giới hạn {_fmt_duration(MAX_DURATION)}.",
                )
        except HTTPException:
            raise
        except Exception:
            pass  # nếu probe lỗi thì cứ thử tải

    tmpdir = tempfile.mkdtemp(prefix="dl_")
    outtmpl = os.path.join(tmpdir, "%(title).150B.%(ext)s")
    opts = _base_ydl_opts()
    opts["outtmpl"] = outtmpl

    if mode == "mp3":
        bitrate = quality if quality in ("128", "192", "320") else "192"
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": bitrate,
            }
        ]
    else:
        try:
            h = int(quality)
        except ValueError:
            h = 720
        # Ưu tiên mp4 để tương thích điện thoại; fallback nếu không có
        opts["format"] = (
            f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
            f"bestvideo[height<={h}]+bestaudio/"
            f"best[height<={h}]/best"
        )
        opts["merge_output_format"] = "mp4"

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.extract_info(url, download=True)
    except Exception as e:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"Tải thất bại: {_short_err(e)}")

    # Tìm file kết quả trong tmpdir
    ext = "mp3" if mode == "mp3" else "mp4"
    files = glob.glob(os.path.join(tmpdir, f"*.{ext}"))
    if not files:
        # fallback: file bất kỳ
        files = [f for f in glob.glob(os.path.join(tmpdir, "*")) if os.path.isfile(f)]
    if not files:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise HTTPException(status_code=500, detail="Không tạo được file kết quả.")

    filepath = max(files, key=os.path.getsize)
    filename = os.path.basename(filepath)
    media_type = "audio/mpeg" if mode == "mp3" else "video/mp4"

    return FileResponse(
        filepath,
        media_type=media_type,
        filename=filename,
        background=BackgroundTask(shutil.rmtree, tmpdir, ignore_errors=True),
    )


@app.get("/api/health")
def health():
    return {"ok": True}


def _short_err(e: Exception) -> str:
    msg = str(e)
    msg = re.sub(r"\x1b\[[0-9;]*m", "", msg)  # bỏ mã màu ANSI
    msg = msg.replace("ERROR: ", "").strip()

    low = msg.lower()
    # Dịch các lỗi hay gặp sang tiếng Việt dễ hiểu
    if "unsupported url" in low:
        return ("Nền tảng này chưa được hỗ trợ (ví dụ Threads). "
                "Hãy thử link YouTube, Facebook, Instagram hoặc TikTok.")
    if "private" in low or "login required" in low or "log in" in low or "sign in" in low:
        return "Video riêng tư/cần đăng nhập nên không tải được."
    if "video unavailable" in low or "not available" in low or "removed" in low:
        return "Video không còn tồn tại hoặc đã bị gỡ."
    if "age" in low and "restrict" in low:
        return "Video giới hạn độ tuổi, cần đăng nhập mới tải được."
    if "geo" in low or "not available in your country" in low:
        return "Video bị chặn theo khu vực địa lý."
    return msg[:200]


def _fmt_duration(secs: Optional[int]) -> str:
    if not secs:
        return ""
    secs = int(secs)
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


# Phục vụ frontend PWA (đặt cuối để không che các route /api)
if os.path.isdir(STATIC_DIR):
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
