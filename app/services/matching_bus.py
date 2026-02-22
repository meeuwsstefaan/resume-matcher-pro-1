from app.extensions import socketio


# Business logic layer

def emit_freelancer_jobs_updated(freelancer_id: int) -> None:
    socketio.emit("jobs_updated", {"freelancer_id": freelancer_id}, room=f"freelancer:{freelancer_id}")


def emit_company_matches_updated(company_id: int) -> None:
    socketio.emit("matches_updated", {"company_id": company_id}, room=f"company:{company_id}")
