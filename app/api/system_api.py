from fastapi import APIRouter

router = APIRouter()


# Cambiamos "/" por "/status" para que no bloquee el index.html
@router.get("/status")
def root():
    return {"status": "AVEN API running ok"}