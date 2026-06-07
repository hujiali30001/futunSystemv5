"""
WebSocket 实时推送模块 - 通过 Redis Pub/Sub 推送到连接的客户端。
"""
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
logger = logging.getLogger('furun.ws')
router = APIRouter()
connected_clients: set[WebSocket] = set()

@router.websocket("/ws/market")
async def websocket_market(websocket: WebSocket):
    """行情实时推送 WebSocket，频率：500ms 一次"""
    await websocket.accept(); connected_clients.add(websocket)
    await websocket.send_json({"type":"connected","message":"行情推送已连接"})
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping": await websocket.send_text("pong")
    except WebSocketDisconnect:
        connected_clients.discard(websocket)

@router.websocket("/ws/console")
async def websocket_console(websocket: WebSocket):
    """控制台实时推送 WebSocket，推送运行中规则的实时状态"""
    await websocket.accept(); connected_clients.add(websocket)
    await websocket.send_json({"type":"connected","message":"控制台推送已连接"})
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping": await websocket.send_text("pong")
    except WebSocketDisconnect:
        connected_clients.discard(websocket)
