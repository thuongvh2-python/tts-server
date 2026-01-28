# VieNeu TTS Server

🎙️ **Vietnamese Text-to-Speech Server** với FastAPI, SQLite database, và GGUF model support.

## ✨ Tính năng

- ✅ Streaming TTS real-time với VieNeu models
- ✅ Hỗ trợ nhiều GGUF models (Q4, Q8, Custom)
- ✅ SQLite database để lưu lịch sử và trạng thái model
- ✅ RESTful API đầy đủ
- ✅ Web UI built-in
- ✅ Voice presets support
- ✅ CPU-only, không cần GPU

## 🚀 Quick Start

### 1. Cài đặt dependencies

```bash
# Tạo virtual environment (khuyến nghị)
python -m venv venv
source venv/bin/activate  # macOS/Linux
# hoặc: venv\Scripts\activate  # Windows

# Cài đặt packages
pip install -r requirements.txt
```

### 2. Chạy server

```bash
python main.py
```

Server sẽ chạy tại: http://localhost:8001

### 3. Truy cập Web UI

Mở trình duyệt: http://localhost:8001

## 📁 Project Structure

```
tts-server/
├── main.py              # FastAPI server chính
├── database.py          # SQLite database module
├── client.html          # Web UI
├── requirements.txt     # Python dependencies
├── models_state.db      # SQLite database (auto-generated)
├── .gitignore          
├── README.md           
└── pyproject.toml      
```

## 🔧 API Endpoints

### Model Management

```bash
# Load model
POST /api/models/load
Body: {"model_key": "q4"}

# Get current model
GET /api/models/current

# Get load history
GET /api/models/history?limit=50

# Get successful models
GET /api/models/successful

# Cleanup old records
POST /api/models/cleanup
Body: {"days": 30}
```

### Legacy/UI Endpoints

```bash
GET /                    # Web UI
GET /models              # List available models
POST /set_model          # Switch model (legacy)
GET /voices              # List voices
GET /stream?text=...     # Stream audio
```

## 🎯 Available Models

| Key | Model | Description |
|-----|-------|-------------|
| `q4` | VieNeu 0.3B Q4_0 | Fast & Light - Recommended |
| `q8` | VieNeu 0.3B Q8_0 | High Quality - Slower |
| `ngochuyen` | VieNeu 0.3B Ngoc Huyen | Q4_0 with Ngoc Huyen voice |

Bạn cũng có thể load custom GGUF model từ Hugging Face:
```bash
curl -X POST http://localhost:8001/api/models/load \
  -H "Content-Type: application/json" \
  -d '{"model_key": "username/model-name-gguf"}'
```

## 📊 Database Schema

### Table: `models`
Lưu lịch sử load model với các trường:
- `id`, `model_key`, `repo_id`, `model_name`
- `status` (loading/success/error)
- `loaded_at`, `error_message`, `metadata`

### Table: `current_model`
Lưu model đang active:
- `model_key`, `repo_id`, `updated_at`

## 🔍 Examples

### Python Client

```python
import requests

# Load model
response = requests.post(
    "http://localhost:8001/api/models/load",
    json={"model_key": "q4"}
)
print(response.json())

# Get current model
response = requests.get("http://localhost:8001/api/models/current")
print(response.json())

# Stream TTS
response = requests.get(
    "http://localhost:8001/stream",
    params={"text": "Xin chào Việt Nam", "voice_id": "default"},
    stream=True
)

with open("output.wav", "wb") as f:
    for chunk in response.iter_content(chunk_size=8192):
        f.write(chunk)
```

### cURL

```bash
# Load model
curl -X POST http://localhost:8001/api/models/load \
  -H "Content-Type: application/json" \
  -d '{"model_key": "q8"}'

# Get history
curl http://localhost:8001/api/models/history?limit=10

# Stream audio
curl "http://localhost:8001/stream?text=Xin%20chào" -o output.wav
```

## 🛠️ Configuration

Để thay đổi cấu hình, chỉnh sửa trong `main.py`:

```python
# Port
uvicorn.run(app, host="0.0.0.0", port=8001)

# Default model
DEFAULT_MODEL = "ngochuyen"

# Database path (in database.py)
DB_PATH = "models_state.db"
```

## ⚙️ System Requirements

- **CPU**: Modern x86_64 processor
- **RAM**: 4GB+ (8GB recommended for Q8 models)
- **Python**: 3.9+
- **OS**: macOS, Linux, Windows

## 🐛 Troubleshooting

### Model không load được
```bash
# Kiểm tra logs trong terminal
# Database sẽ tự động lưu error message
curl http://localhost:8001/api/models/history | jq
```

### Port đã được sử dụng
Đổi port trong `main.py`:
```python
uvicorn.run(app, host="0.0.0.0", port=8002)  # Đổi 8001 -> 8002
```

### Database bị lỗi
```bash
# Xóa và tạo lại database
rm models_state.db
python main.py  # Sẽ tự động tạo DB mới
```

## 📝 License

MIT License - Tự do sử dụng và chỉnh sửa.

## 🤝 Contributing

Contributions welcome! Please feel free to submit a Pull Request.

## 📞 Support

- Issues: [GitHub Issues](https://github.com/yourrepo/tts-server/issues)
- Docs: Xem `API_DOCUMENTATION.md` để biết chi tiết API

---

Made with ❤️ for Vietnamese TTS
