from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def root():
    return {"status": "AVEN API running ok"}