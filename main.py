from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from MindMateAI.Workflow.workflow import GraphBuilder
from starlette.responses import JSONResponse
from pydantic import BaseModel, field_validator
from dotenv import load_dotenv
from MindMateAI.logger import logger
import traceback
import os
import json
import uuid
import asyncio
from typing import Optional, Dict, List

load_dotenv()

app = FastAPI(
    title="MindMateAI API",
    description="CBT-powered mental health support API with anonymous peer support",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ══════════════════════════════════════════════════════════════
# MODELS
# ══════════════════════════════════════════════════════════════

class QueryRequest(BaseModel):
    question: str

    @field_validator("question")
    @classmethod
    def question_must_not_be_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("question must not be empty")
        if len(v) > 2000:
            raise ValueError("question must be under 2000 characters")
        return v


class FeedbackRequest(BaseModel):
    session_id: str = ""
    message_index: int = 0
    feedback: str  # "helpful" | "unhelpful"

    @field_validator("feedback")
    @classmethod
    def validate_feedback(cls, v: str) -> str:
        if v not in ("helpful", "unhelpful"):
            raise ValueError("feedback must be 'helpful' or 'unhelpful'")
        return v


# ══════════════════════════════════════════════════════════════
# PEER MATCH — in-memory state
# ══════════════════════════════════════════════════════════════

# Queues for Users and Experts
_match_queue_lock = asyncio.Lock()
_waiting_users: List[Dict] = []     # { "ws": WebSocket, "nickname": str, "room_id": str }
_available_experts: List[Dict] = [] # { "ws": WebSocket, "nickname": str, "room_id": str }
_waiting_peers: List[Dict] = []     # { "ws": WebSocket, "nickname": str, "room_id": str, "topic": str }

# Signal rooms: room_id → list of up to 2 WebSocket connections
_signal_rooms: Dict[str, List[WebSocket]] = {}


# ══════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════

def _build_initial_state(question: str) -> dict:
    """Clean initial state aligned with the current MentalHealthState schema."""
    return {
        "user_query":      question,
        "emotion":         "",
        "cbt_response":    "",
        "final_output":    "",
        "ethical_check":   False,
        "messages":        [],
        "retry_count":     0,
        "remaining_steps": 20,
    }


async def _safe_send(ws: WebSocket, payload: dict):
    """Send JSON safely, ignoring closed connections."""
    try:
        await ws.send_text(json.dumps(payload))
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════
# ROUTES — REST
# ══════════════════════════════════════════════════════════════

@app.post("/query")
async def query_endpoint(query: QueryRequest):
    logger.info(f"Received query: {query.question[:80]}...")
    try:
        graph_builder = GraphBuilder()
        react_app = graph_builder()

        initial_state = _build_initial_state(query.question)
        output = react_app.invoke(initial_state)

        if isinstance(output, dict) and output.get("final_output"):
            final_output = output["final_output"]
        else:
            logger.error(f"Unexpected output shape: {output}")
            final_output = (
                "Something went wrong while generating your response. "
                "If you're in distress, please reach out to a mental health professional "
                "or call/text 988 (Suicide & Crisis Lifeline)."
            )

        logger.info(
            f"Pipeline complete | emotion={output.get('emotion')} | "
            f"ethical={'PASS' if output.get('ethical_check') else 'FAIL'} | "
            f"retries={output.get('retry_count', 0)}"
        )

        return {
            "answer": final_output,
            "meta": {
                "emotion": output.get("emotion"),
                "retries": output.get("retry_count", 0),
            }
        }

    except Exception as e:
        logger.error(f"Pipeline error: {e}\n{traceback.format_exc()}")
        return JSONResponse(
            status_code=500,
            content={
                "error": "An internal error occurred. Please try again.",
                "detail": str(e),
            },
        )


@app.post("/feedback")
async def feedback_endpoint(feedback: FeedbackRequest):
    """Log user feedback on AI responses. Stored in-memory for now (MVP)."""
    logger.info(
        f"Feedback received | index={feedback.message_index} "
        f"| type={feedback.feedback} | session={feedback.session_id[:8] if feedback.session_id else 'anon'}"
    )
    # In a production system you'd persist this to a DB
    return {"status": "ok", "received": feedback.feedback}


@app.get("/health")
async def health():
    return {"status": "ok", "version": "2.0.0"}


# ══════════════════════════════════════════════════════════════
# WEBSOCKET — Anonymous Peer Matching & Chat
# ══════════════════════════════════════════════════════════════

@app.websocket("/ws/peer-match")
async def peer_match_ws(ws: WebSocket):
    """
    Anonymous peer matching WebSocket.

    Protocol (JSON messages):
      Client → Server:
        { "type": "message", "text": "..." }  — relay chat message to partner
        { "type": "leave" }                    — disconnect gracefully

      Server → Client:
        { "type": "paired",   "partnerNickname": "...", "roomId": "..." }
        { "type": "message",  "from": "...", "text": "..." }
        { "type": "partner_left" }
        { "type": "error",    "detail": "..." }
    """
    global _waiting_users, _available_experts, _waiting_peers

    await ws.accept()

    # Extract nickname and role from query params
    raw_qs = ws.query_string.decode() if ws.query_string else ""
    nickname = "Anonymous"
    role = "user"
    topic = ""
    for pair in raw_qs.split("&"):
        if pair.startswith("nickname="):
            nickname = pair[len("nickname="):].replace("%20", " ")[:32]
        elif pair.startswith("role="):
            role = pair[len("role="):][:10]
        elif pair.startswith("topic="):
            topic = pair[len("topic="):][:30]

    room_id = str(uuid.uuid4())
    partner_ws: Optional[WebSocket] = None
    partner_nick = ""

    try:
        async with _match_queue_lock:
            if role == "expert":
                if _waiting_users:
                    # Pair with the first waiting user
                    waiting = _waiting_users.pop(0)
                    partner_ws   = waiting["ws"]
                    partner_nick = waiting["nickname"]
                    shared_room  = waiting["room_id"]
                    logger.info(f"Expert paired | {nickname} (Expert) <-> {partner_nick} (User) | room={shared_room}")
                    
                    # Notify both
                    await _safe_send(ws, {
                        "type":            "paired",
                        "partnerNickname": partner_nick,
                        "roomId":          shared_room,
                    })
                    await _safe_send(partner_ws, {
                        "type":            "paired",
                        "partnerNickname": f"{nickname} (Expert)",
                        "roomId":          shared_room,
                    })
                else:
                    # Expert waits for a user
                    _available_experts.append({"ws": ws, "nickname": nickname, "room_id": room_id})
                    logger.info(f"Expert waiting | nick={nickname}")
            else:
                # Role is user
                if _available_experts:
                    # Pair with the first available expert
                    expert = _available_experts.pop(0)
                    partner_ws   = expert["ws"]
                    partner_nick = expert["nickname"]
                    shared_room  = room_id  # We use the user's room_id as the shared room
                    
                    logger.info(f"User paired | {nickname} (User) <-> {partner_nick} (Expert) | room={shared_room}")
                    
                    # Notify both
                    await _safe_send(ws, {
                        "type":            "paired",
                        "partnerNickname": f"{partner_nick} (Expert)",
                        "roomId":          shared_room,
                    })
                    await _safe_send(partner_ws, {
                        "type":            "paired",
                        "partnerNickname": nickname,
                        "roomId":          shared_room,
                    })
                else:
                    # User waits for an expert
                    _waiting_users.append({"ws": ws, "nickname": nickname, "room_id": room_id})
                    logger.info(f"User waiting | nick={nickname}")
            elif role == "peer":
                if _waiting_peers:
                    # Find a peer with the same topic, or just the first peer if topic is empty
                    match_idx = -1
                    if topic:
                        for i, p in enumerate(_waiting_peers):
                            if p.get("topic") == topic:
                                match_idx = i
                                break
                    if match_idx == -1:
                        # Fallback to first available peer
                        match_idx = 0

                    waiting = _waiting_peers.pop(match_idx)
                    partner_ws   = waiting["ws"]
                    partner_nick = waiting["nickname"]
                    shared_room  = waiting["room_id"]
                    logger.info(f"Peers paired | {nickname} <-> {partner_nick} | room={shared_room} | topic={topic}")
                    
                    # Notify both
                    await _safe_send(ws, {
                        "type":            "paired",
                        "partnerNickname": partner_nick,
                        "roomId":          shared_room,
                    })
                    await _safe_send(partner_ws, {
                        "type":            "paired",
                        "partnerNickname": nickname,
                        "roomId":          shared_room,
                    })
                else:
                    # Peer waits for another peer
                    _waiting_peers.append({"ws": ws, "nickname": nickname, "room_id": room_id, "topic": topic})
                    logger.info(f"Peer waiting | nick={nickname} | topic={topic}")

        # Message relay loop
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue

            if msg.get("type") == "leave":
                break

            if msg.get("type") == "message" and partner_ws:
                await _safe_send(partner_ws, {
                    "type": "message",
                    "from": nickname,
                    "text": str(msg.get("text", ""))[:2000],
                })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"Peer match error: {e}")
        await _safe_send(ws, {"type": "error", "detail": str(e)})
    finally:
        # Remove from queue if still waiting
        async with _match_queue_lock:
            _waiting_users = [u for u in _waiting_users if u["ws"] is not ws]
            _available_experts = [e for e in _available_experts if e["ws"] is not ws]
            _waiting_peers = [p for p in _waiting_peers if p["ws"] is not ws]

        # Notify partner that we left
        if partner_ws:
            await _safe_send(partner_ws, {"type": "partner_left"})

        logger.info(f"Peer disconnected | nick={nickname}")


# ══════════════════════════════════════════════════════════════
# WEBSOCKET — WebRTC Signaling (for anonymous voice calls)
# ══════════════════════════════════════════════════════════════

@app.websocket("/ws/signal/{room_id}")
async def signal_ws(ws: WebSocket, room_id: str):
    """
    WebRTC signaling server — relays SDP offers/answers and ICE candidates
    between two peers in the same room.

    Protocol (JSON messages relayed verbatim):
      { "type": "join",   "nick": "..." }      — announce join (server sends "ready" to first peer)
      { "type": "offer",  "sdp": {...} }        — SDP offer from caller
      { "type": "answer", "sdp": {...} }        — SDP answer from callee
      { "type": "ice",    "candidate": {...} }  — ICE candidate
      { "type": "leave" }                       — end call
    """
    await ws.accept()

    if room_id not in _signal_rooms:
        _signal_rooms[room_id] = []

    room = _signal_rooms[room_id]

    if len(room) >= 2:
        await _safe_send(ws, {"type": "error", "detail": "Room is full"})
        await ws.close()
        return

    room.append(ws)
    is_first = len(room) == 1
    logger.info(f"Signal room={room_id} | peers={len(room)}")

    # Tell the first peer to create the offer once the second joins
    if not is_first:
        await _safe_send(room[0], {"type": "ready"})

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue

            if msg.get("type") == "leave":
                break

            # Relay to all OTHER peers in room
            for peer in room:
                if peer is not ws:
                    await _safe_send(peer, msg)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"Signal error room={room_id}: {e}")
    finally:
        if ws in room:
            room.remove(ws)

        # Notify remaining peers
        for peer in room:
            await _safe_send(peer, {"type": "leave"})

        # Cleanup empty rooms
        if not room:
            _signal_rooms.pop(room_id, None)

        logger.info(f"Signal peer left room={room_id}")