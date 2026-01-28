import time
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
import uvicorn
from vieneu import Vieneu
import io
import wave
import database as db

# ==========================================
# CONFIG GGUF MODELS
# ==========================================
AVAILABLE_MODELS = {
    "q4": {
        "id": "pnnbao-ump/VieNeu-TTS-0.3B-q4-gguf",
        "name": "VieNeu 0.3B (Q4_0) - Fast/Light",
        "desc": "Recommended for most CPUs (Speed > Quality)"
    },
    "q8": {
        "id": "pnnbao-ump/VieNeu-TTS-0.3B-q8-gguf",
        "name": "VieNeu 0.3B (Q8_0) - High Quality",
        "desc": "Higher quality but slower (Requires strong CPU)"
    },
    "ngochuyen": {
        "id": "pnnbao-ump/VieNeu-TTS-0.3B-ngoc-huyen-gguf-Q4_0",
        "name": "VieNeu 0.3B (Q4_0) - Ngoc Huyen",
        "desc": "Ngoc Huyen Voice"
    }
}

DEFAULT_MODEL = "ngochuyen"
current_model_id = DEFAULT_MODEL
app = FastAPI()

# Global TTS Instance
tts = None

def load_model_instance(model_key):
    global tts, current_model_id
    print(f"⏳ Loading Model: {model_key}...")
    
    repo_id = ""
    model_name = None
    model_desc = None
    
    # Check if this is a preset model key
    if model_key in AVAILABLE_MODELS:
        repo_id = AVAILABLE_MODELS[model_key]["id"]
        model_name = AVAILABLE_MODELS[model_key]["name"]
        model_desc = AVAILABLE_MODELS[model_key]["desc"]
    else:
        # Assume it's a custom Hugging Face Repo ID
        # Validation: Must contain 'gguf' (case-insensitive)
        if "gguf" not in model_key.lower():
            error_msg = "Custom Model ID must contain 'gguf' (e.g. user/model-gguf)"
            db.save_model_load(
                model_key=model_key,
                repo_id=model_key,
                status="error",
                error_message=error_msg
            )
            raise ValueError(error_msg)
        
        repo_id = model_key.strip()
        model_name = f"Custom: {repo_id}"
        print(f"🔄 Custom Model Detected: {repo_id}")

    # Save loading state to DB
    db.save_model_load(
        model_key=model_key,
        repo_id=repo_id,
        model_name=model_name,
        model_desc=model_desc,
        status="loading"
    )

    # Reload TTS
    try:
        new_tts = Vieneu(
            mode='standard', 
            backbone_repo=repo_id,
            backbone_device="cpu", 
            codec_repo="neuphonic/neucodec-onnx-decoder-int8", 
            codec_device="cpu" 
        )
        tts = new_tts
        current_model_id = model_key
        
        # Save success state to DB
        db.save_model_load(
            model_key=model_key,
            repo_id=repo_id,
            model_name=model_name,
            model_desc=model_desc,
            status="success"
        )
        db.set_current_model(model_key, repo_id)
        
        print(f"✅ Model Loaded Successfully: {repo_id}")
    except Exception as e:
        error_msg = str(e)
        print(f"❌ Failed to load model {repo_id}: {e}")
        
        # Save error state to DB
        db.save_model_load(
            model_key=model_key,
            repo_id=repo_id,
            model_name=model_name,
            model_desc=model_desc,
            status="error",
            error_message=error_msg
        )
        raise e

# Initial Load
try:
    load_model_instance(DEFAULT_MODEL)
except Exception:
    print("⚠️ Initial model load failed. Server running but needs valid model.")


# ==========================================
# UI SERVING
# ==========================================
try:
    with open("./client.html", "r", encoding="utf-8") as f:
        HTML_CONTENT = f.read()
    HTML_CONTENT = HTML_CONTENT.replace("VieNeu Stream", "VieNeu GGUF (CPU)")
    HTML_CONTENT = HTML_CONTENT.replace("Server: LMDeploy (Remote)", "Server: Local GGUF (CPU)")
except FileNotFoundError:
    HTML_CONTENT = "<h1>Error: client.html missing</h1>"

@app.get("/")
async def get_ui():
    return HTMLResponse(content=HTML_CONTENT)

@app.get("/models")
async def get_models():
    """Return available models"""
    return [
        {"key": k, "name": v["name"], "desc": v["desc"], "active": k == current_model_id}
        for k, v in AVAILABLE_MODELS.items()
    ]

from pydantic import BaseModel
class ModelRequest(BaseModel):
    model_key: str

@app.post("/set_model")
async def set_model(req: ModelRequest):
    """Switch Model"""
    try:
        load_model_instance(req.model_key)
        return {"status": "ok", "current_model": req.model_key}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# ==========================================
# NEW API ENDPOINTS FOR MODEL MANAGEMENT
# ==========================================

@app.post("/api/models/load")
async def api_load_model(req: ModelRequest):
    """Load a specific model (same as set_model but with better naming)"""
    try:
        load_model_instance(req.model_key)
        current = db.get_current_model()
        return {
            "status": "success",
            "model": current,
            "message": f"Model {req.model_key} loaded successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/models/current")
async def api_get_current_model():
    """Get the current active model from database"""
    current = db.get_current_model()
    if not current:
        return {
            "status": "no_model",
            "message": "No model is currently loaded"
        }
    return {
        "status": "success",
        "model": current
    }

@app.get("/api/models/history")
async def api_get_model_history(limit: int = 50):
    """Get model load history"""
    try:
        history = db.get_model_history(limit=limit)
        return {
            "status": "success",
            "count": len(history),
            "history": history
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/models/successful")
async def api_get_successful_models():
    """Get all models that have been successfully loaded"""
    try:
        models = db.get_successful_loads()
        return {
            "status": "success",
            "count": len(models),
            "models": models
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class CleanupRequest(BaseModel):
    days: int = 30

@app.post("/api/models/cleanup")
async def api_cleanup_history(req: CleanupRequest):
    """Delete old model load records"""
    try:
        deleted = db.cleanup_old_records(days=req.days)
        return {
            "status": "success",
            "deleted_count": deleted,
            "message": f"Deleted {deleted} records older than {req.days} days"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/voices")
async def get_voices():
    """Return list of available voices. If none/error, return instruction."""
    try:
        if tts is None:
             return [{"id": "error", "name": "Model not loaded yet"}]

        voices = tts.list_preset_voices()
        
        if not voices:
             # Voices.json missing or empty
             return [{"id": "error_no_voices", "name": "⚠️ ERROR: No voices found! Please create voices.json in the model folder."}]

        # Normalize to list of objects for easier JS handling
        result = []
        if isinstance(voices[0], tuple):
            for desc, vid in voices:
                result.append({"id": vid, "name": desc})
        else:
            # Fallback if list is just strings
            for vid in voices:
                result.append({"id": vid, "name": vid})
        return result
    except Exception as e:
        print(f"Error listing voices: {e}")
        return [{"id": "error_exception", "name": f"⚠️ Error loading voices: {str(e)}"}]

def float32_to_pcm16(audio_float):
    """Convert float32 [-1, 1] to int16 bytes"""
    audio_int16 = (audio_float * 32767).clip(-32768, 32767).astype(np.int16)
    return audio_int16.tobytes()

@app.get("/stream")
async def stream_audio(text: str, voice_id: str = None):
    """Streaming Endpoint with Voice Support"""
    
    voice_data = None
    if voice_id:
        try:
            voice_data = tts.get_preset_voice(voice_id)
        except Exception:
            print(f"Voice {voice_id} not found, using default.")

    def audio_generator():
        header = io.BytesIO()
        with wave.open(header, 'wb') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(24000)
            wav_file.setnframes(100_000_000) 
        yield header.getvalue()
        
        start = time.time()
        count = 0
        try:
            for chunk in tts.infer_stream(text, voice=voice_data):
                if count == 0:
                     print(f"⚡ First sound in {time.time() - start:.3f}s")
                count += 1
                yield float32_to_pcm16(chunk)
                time.sleep(0.001) 
                
        except Exception as e:
            print(f"Error during inference: {e}")

    return StreamingResponse(audio_generator(), media_type="audio/wav")

if __name__ == "__main__":
    print("🌍 Open http://localhost:8001 to test GGUF Streaming")
    uvicorn.run(app, host="0.0.0.0", port=8001)
