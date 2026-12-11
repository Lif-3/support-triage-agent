"""FastAPI app: a webhook that any helpdesk, form or n8n/Zapier flow can POST to."""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import store
from .classifier import get_classifier, timed_triage
from .policy import decide
from .schemas import TicketIn, TriageResult

app = FastAPI(title="Support Triage Agent", version="1.0.0")
classifier = get_classifier()
STATIC = Path(__file__).parent / "static"


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "classifier": classifier.name}


@app.post("/webhook/ticket", response_model=TriageResult)
def triage_ticket(ticket: TicketIn):
    try:
        triage, latency = timed_triage(classifier, ticket)
    except Exception as exc:  # model or network failure: keep the ticket, send it to a person
        raise HTTPException(status_code=502, detail=f"Triage failed, route manually: {exc}") from exc
    decision = decide(triage)
    status = "needs_approval" if decision.needs_human else ("auto_replied" if decision.auto_reply_allowed else "routed")
    tid = store.insert(ticket.model_dump(), triage.model_dump(mode="json"), decision.model_dump(), status, classifier.name, latency)
    return TriageResult(id=tid, ticket=ticket, triage=triage, decision=decision, status=status, model=classifier.name, latency_ms=latency)


@app.get("/tickets")
def list_tickets(status: str | None = None):
    return store.list_all(status)


@app.post("/tickets/{ticket_id}/approve")
def approve(ticket_id: int):
    row = store.get(ticket_id)
    if not row:
        raise HTTPException(404, "No such ticket")
    if row["status"] != "needs_approval":
        raise HTTPException(409, f"Ticket is {row['status']}, not waiting for approval")
    store.set_status(ticket_id, "approved")
    return {"id": ticket_id, "status": "approved"}


@app.post("/tickets/{ticket_id}/reject")
def reject(ticket_id: int):
    if not store.get(ticket_id):
        raise HTTPException(404, "No such ticket")
    store.set_status(ticket_id, "rejected")
    return {"id": ticket_id, "status": "rejected"}
