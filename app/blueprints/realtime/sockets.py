from flask_socketio import join_room, emit


# implied by imports
#
# This is where your Socket.IO behavior lives (websocket-like realtime events).
#
# Tech involved: Flask-SocketIO.
# This part runs alongside HTTP under the same server process (socketio.run(app, ...)).


def register_socket_handlers(socketio):
    @socketio.on("connect")
    def on_connect():
        emit("connected", {"ok": True})

    @socketio.on("join")
    def on_join(data):
        room = (data or {}).get("room")
        if not room:
            emit("error", {"error": "room_required"})
            return
        join_room(room)
        emit("joined", {"room": room})

    # Attaches event listeners (e.g., @socketio.on("event") ...) to your Socket.IO server.
    @socketio.on("disconnect")
    def on_disconnect():
        pass
