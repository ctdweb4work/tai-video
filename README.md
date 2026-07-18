# Tải Video — MP3 / MP4 (YouTube, Facebook, TikTok, Instagram…)

Webapp mobile-first: dán link → xem trước → chọn chất lượng MP4/MP3 → tải về máy.
Backend `FastAPI + yt-dlp + ffmpeg`, frontend PWA cùng origin (không lo CORS).

## Cấu trúc
```
tai-video/
├── backend/
│   ├── main.py           # API: /api/info, /api/download
│   └── requirements.txt
├── static/               # PWA (index.html, sw.js, manifest, icons)
├── Dockerfile            # đã kèm ffmpeg
└── render.yaml           # cấu hình deploy Render
```

## Deploy lên Render (free) — khuyên dùng
1. Đẩy thư mục này lên 1 repo GitHub (tài khoản `ctdweb4work`).
2. Vào https://render.com → **New +** → **Web Service** → chọn repo.
3. Render tự nhận `Dockerfile` (runtime = Docker). Plan **Free**. Nhấn **Create**.
   - Hoặc dùng **Blueprint** để Render đọc `render.yaml`.
4. Chờ build (~3–5 phút) → được URL dạng `https://tai-video-xxxx.onrender.com`.
5. Mở URL đó trên điện thoại → **Thêm vào màn hình chính** để dùng như app.

> Lưu ý free tier: dịch vụ **ngủ** sau ~15 phút không dùng (lần mở đầu chờ ~30s để thức dậy).
> YouTube đôi khi chặn IP máy chủ — nếu gặp lỗi, xem mục Cookies bên dưới.

## Chạy thử trên máy (local)
Cần Python 3.10+ và ffmpeg trong PATH.
```powershell
cd C:\Users\HP\tai-video
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
uvicorn backend.main:app --reload --port 8000
```
Mở http://localhost:8000 . Muốn dùng trên điện thoại cùng WiFi:
`uvicorn backend.main:app --host 0.0.0.0 --port 8000` rồi vào `http://<IP-máy>:8000`.

## Biến môi trường
| Biến | Mặc định | Ý nghĩa |
|------|----------|---------|
| `MAX_DURATION` | `5400` | Giới hạn thời lượng (giây). `0` = bỏ giới hạn. |
| `PORT` | `8000` | Host cấp tự động (Render). |

## Video riêng tư cần đăng nhập (Facebook, tuổi giới hạn…)
yt-dlp cần cookie. Nâng cấp sau bằng cách gắn file `cookies.txt` và thêm
`opts["cookiefile"]=...` trong `backend/main.py`. Bản hiện tại xử lý video công khai.

## Lưu ý pháp lý
Chỉ tải nội dung bạn có quyền (video của bạn, nội dung được phép chia sẻ). Tôn trọng
bản quyền và điều khoản của từng nền tảng.
