from fastapi import APIRouter, Request

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/ping")
async def enqueue_ping(request: Request, message: str = "hello"):
    job = await request.app.state.arq.enqueue_job("ping", message)
    return {"job_id": job.job_id}
