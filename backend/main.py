import math

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.inci_lookup import blend_entries
from backend.schemas import SummaryRequest

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)


# FastAPI's default 422 handler, with one difference: a NaN or Infinity in the
# rejected input is echoed back as text ("nan", "inf"). JSON cannot hold those
# numbers, so without this the default handler crashes and the user gets a 500.
@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    finite_or_text = {float: lambda x: x if math.isfinite(x) else str(x)}
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(exc.errors(), custom_encoder=finite_or_text)})


# the body is checked by SummaryRequest; a rule violation becomes a 422 before this runs
@app.post("/summary")
def post_summary(request: SummaryRequest):
    return blend_entries(request.ingredients)
