"""
🚀 HIGH-PERFORMANCE GOOGLE INDEX CHECKER WEB APP
FastAPI + WebSocket real-time progress + Admin controls
"""

import asyncio
import json
import os
import time
from pathlib import Path
from typing import List, Dict, Optional, Set
from datetime import datetime

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, FileResponse
from starlette.requests import Request
import uvicorn

from high_performance_checker import (
    run_high_performance_check, 
    PerformanceStats, 
    CheckResult
)

# Global state management
app = FastAPI(title="High-Performance Google Index Checker", version="1.0.0")
templates = Jinja2Templates(directory="templates")

# Configuration that can be updated via admin endpoint
CONFIG = {
    "user_agents": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ],
    "result_selectors": [
        'div[class*="g "]',
        'div.yuRUbf', 
        'h3',
        'div.tF2Cxc',
        'div.kvKEAb'
    ],
    "adaptive_delays": {
        "success_min": 2.0,
        "success_max": 5.0,
        "failure_min": 10.0,
        "failure_max": 15.0,
        "rate_limit": 30.0
    },
    "whitelist_domains": set(),
    "max_concurrent_pages": 8,
    "enable_multiprocessing": True
}

# Active connections for WebSocket
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            
    async def send_personal_message(self, message: dict, websocket: WebSocket):
        try:
            await websocket.send_json(message)
        except:
            self.disconnect(websocket)
            
    async def broadcast(self, message: dict):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                disconnected.append(connection)
                
        # Clean up disconnected clients
        for conn in disconnected:
            self.disconnect(conn)

manager = ConnectionManager()

# Processing state
processing_state = {
    "is_running": False,
    "current_job": None,
    "start_time": None,
    "total_urls": 0,
    "processed_urls": 0,
    "current_url": "",
    "stats": PerformanceStats(),
    "results": [],
    "output_file": None
}

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Main page"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    """Admin configuration page"""
    return templates.TemplateResponse("admin.html", {
        "request": request,
        "config": CONFIG
    })

@app.post("/admin/config")
async def update_config(
    user_agents: str = Form(...),
    result_selectors: str = Form(...),
    success_delay_min: float = Form(...),
    success_delay_max: float = Form(...),
    failure_delay_min: float = Form(...),
    failure_delay_max: float = Form(...),
    rate_limit_delay: float = Form(...),
    whitelist_domains: str = Form(""),
    max_concurrent_pages: int = Form(...),
    enable_multiprocessing: bool = Form(False)
):
    """Update configuration via admin panel"""
    try:
        CONFIG["user_agents"] = [ua.strip() for ua in user_agents.split('\n') if ua.strip()]
        CONFIG["result_selectors"] = [sel.strip() for sel in result_selectors.split('\n') if sel.strip()]
        CONFIG["adaptive_delays"] = {
            "success_min": success_delay_min,
            "success_max": success_delay_max,
            "failure_min": failure_delay_min,
            "failure_max": failure_delay_max,
            "rate_limit": rate_limit_delay
        }
        CONFIG["whitelist_domains"] = set(domain.strip() for domain in whitelist_domains.split('\n') if domain.strip())
        CONFIG["max_concurrent_pages"] = max_concurrent_pages
        CONFIG["enable_multiprocessing"] = enable_multiprocessing
        
        await manager.broadcast({
            "type": "config_updated",
            "message": "Configuration updated successfully"
        })
        
        return {"status": "success", "message": "Configuration updated"}
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Configuration update failed: {str(e)}")

@app.get("/admin/config")
async def get_config():
    """Get current configuration as JSON"""
    return {
        "config": {
            **CONFIG,
            "whitelist_domains": list(CONFIG["whitelist_domains"])
        }
    }

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload URL file for processing"""
    if not file.filename.endswith('.txt'):
        raise HTTPException(status_code=400, detail="Only .txt files are allowed")
    
    # Create uploads directory
    uploads_dir = Path("uploads")
    uploads_dir.mkdir(exist_ok=True)
    
    # Save uploaded file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{file.filename}"
    filepath = uploads_dir / filename
    
    content = await file.read()
    with open(filepath, "wb") as f:
        f.write(content)
    
    # Count URLs
    urls = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                urls.append(line)
    
    return {
        "status": "success",
        "filename": filename,
        "filepath": str(filepath),
        "url_count": len(urls)
    }

@app.post("/start_check")
async def start_check(
    filepath: str = Form(...),
    concurrency: int = Form(8),
    min_delay: float = Form(2.0),
    max_delay: float = Form(5.0),
    use_multiprocessing: bool = Form(False),
    whitelist_domains: str = Form("")
):
    """Start the index checking process"""
    if processing_state["is_running"]:
        raise HTTPException(status_code=400, detail="Check already in progress")
    
    if not os.path.exists(filepath):
        raise HTTPException(status_code=400, detail="File not found")
    
    # Parse whitelist domains
    whitelist = []
    if whitelist_domains.strip():
        whitelist = [domain.strip() for domain in whitelist_domains.split('\n') if domain.strip()]
    
    # Initialize processing state
    processing_state.update({
        "is_running": True,
        "current_job": {
            "filepath": filepath,
            "concurrency": concurrency,
            "min_delay": min_delay,
            "max_delay": max_delay,
            "use_multiprocessing": use_multiprocessing,
            "whitelist_domains": whitelist
        },
        "start_time": time.time(),
        "total_urls": 0,
        "processed_urls": 0,
        "current_url": "",
        "stats": PerformanceStats(),
        "results": []
    })
    
    # Generate output filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"results/index_results_{timestamp}.csv"
    processing_state["output_file"] = output_file
    
    # Create results directory
    Path("results").mkdir(exist_ok=True)
    
    # Start processing in background
    asyncio.create_task(run_check_process(
        filepath, 
        output_file, 
        concurrency, 
        min_delay, 
        max_delay, 
        whitelist, 
        use_multiprocessing
    ))
    
    return {"status": "started", "output_file": output_file}

async def progress_callback(current: int, total: int, url: str, result: Optional[CheckResult], stats: PerformanceStats):
    """Callback for progress updates during checking"""
    processing_state.update({
        "total_urls": total,
        "processed_urls": current,
        "current_url": url,
        "stats": stats
    })
    
    if result:
        processing_state["results"].append(result)
    
    # Calculate ETA
    elapsed = time.time() - processing_state["start_time"]
    if current > 0:
        avg_time_per_url = elapsed / current
        remaining_urls = total - current
        eta_seconds = remaining_urls * avg_time_per_url
    else:
        eta_seconds = 0
    
    # Broadcast progress to all connected clients
    await manager.broadcast({
        "type": "progress",
        "data": {
            "current": current,
            "total": total,
            "current_url": url,
            "progress_percentage": (current / total * 100) if total > 0 else 0,
            "elapsed_time": elapsed,
            "eta_seconds": eta_seconds,
            "stats": {
                "total_checked": stats.total_checked,
                "indexed_count": stats.indexed_count,
                "average_response_time": stats.average_response_time,
                "requests_per_minute": stats.requests_per_minute,
                "playwright_usage": stats.playwright_usage,
                "requests_usage": stats.requests_usage,
                "errors": stats.errors
            },
            "latest_result": asdict(result) if result else None
        }
    })

async def run_check_process(
    input_file: str,
    output_file: str, 
    concurrency: int,
    min_delay: float,
    max_delay: float,
    whitelist_domains: List[str],
    use_multiprocessing: bool
):
    """Run the checking process with progress updates"""
    try:
        await manager.broadcast({
            "type": "status",
            "message": f"Starting high-performance check with {concurrency} concurrent pages..."
        })
        
        await run_high_performance_check(
            input_file=input_file,
            output_file=output_file,
            concurrency=concurrency,
            min_delay=min_delay,
            max_delay=max_delay,
            whitelist_domains=whitelist_domains,
            use_multiprocessing=use_multiprocessing,
            progress_callback=progress_callback
        )
        
        await manager.broadcast({
            "type": "completed",
            "message": "Index check completed successfully!",
            "output_file": output_file,
            "stats": asdict(processing_state["stats"])
        })
        
    except Exception as e:
        await manager.broadcast({
            "type": "error",
            "message": f"Check failed: {str(e)}"
        })
        
    finally:
        processing_state["is_running"] = False

@app.get("/status")
async def get_status():
    """Get current processing status"""
    return processing_state

@app.get("/download/{filename}")
async def download_file(filename: str):
    """Download result file"""
    filepath = Path("results") / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        path=filepath,
        media_type='text/csv',
        filename=filename
    )

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates"""
    await manager.connect(websocket)
    
    try:
        # Send initial status
        await manager.send_personal_message({
            "type": "connected",
            "message": "Connected to high-performance checker",
            "status": processing_state
        }, websocket)
        
        while True:
            # Keep connection alive and handle client messages
            try:
                data = await websocket.receive_text()
                message = json.loads(data)
                
                if message.get("type") == "ping":
                    await manager.send_personal_message({
                        "type": "pong",
                        "timestamp": time.time()
                    }, websocket)
                    
            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                pass
                
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)

# Setup static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")

# Helper function to convert dataclass to dict (since asdict is not imported)
def asdict(obj):
    """Convert dataclass to dictionary"""
    if hasattr(obj, '__dict__'):
        return obj.__dict__
    return obj

if __name__ == "__main__":
    uvicorn.run(
        "web_app:app",
        host="0.0.0.0",
        port=5000,
        reload=True,
        log_level="info"
    )